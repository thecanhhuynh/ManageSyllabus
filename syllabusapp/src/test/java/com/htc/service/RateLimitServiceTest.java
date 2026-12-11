package com.htc.service;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

import com.htc.config.RateLimitFilter;
import com.htc.config.RateLimitProperties;
import com.htc.config.RateLimitProperties.RefillType;
import com.htc.config.RateLimitProperties.Rule;
import com.htc.controller.PublishController;
import com.htc.service.RateLimitService.RateLimitResult;
import java.nio.charset.StandardCharsets;
import java.util.List;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.http.converter.StringHttpMessageConverter;
import org.springframework.test.util.ReflectionTestUtils;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;

/**
 * Unit test và MockMvc test cho Bucket4j RateLimitService & RateLimitFilter (GREEDY và INTERVALLY).
 */
class RateLimitServiceTest {

    private RateLimitProperties properties;
    private RateLimitService rateLimitService;

    @BeforeEach
    void setUp() {
        properties = new RateLimitProperties();
        properties.setEnabled(true);
        properties.setCacheMaxSize(1000);
        properties.setCacheExpireMinutes(5);

        Rule publishRule = new Rule();
        publishRule.setName("publish-template");
        publishRule.setPathPattern("/api/publish-template/**");
        publishRule.setRefillType(RefillType.INTERVALLY);
        publishRule.setCapacity(5);
        publishRule.setRefillTokens(5);
        publishRule.setRefillPeriodSeconds(60);

        Rule defaultRule = new Rule();
        defaultRule.setName("default-api");
        defaultRule.setPathPattern("/api/**");
        defaultRule.setRefillType(RefillType.GREEDY);
        defaultRule.setCapacity(3);
        defaultRule.setRefillTokens(3);
        defaultRule.setRefillPeriodSeconds(60);

        properties.setRules(List.of(publishRule, defaultRule));
        rateLimitService = new RateLimitService(properties);
    }

    @Test
    void intervallyRuleAllowsFivePublishCallsAndBlocksSixth() {
        for (int i = 0; i < 5; i++) {
            RateLimitResult res = rateLimitService.tryConsume("/api/publish-template/10", "user:specialist1");
            assertTrue(res.allowed());
            assertEquals(4 - i, res.remainingTokens());
            assertEquals(RefillType.INTERVALLY, res.refillType());
            assertEquals("publish-template", res.ruleName());
        }

        RateLimitResult blocked = rateLimitService.tryConsume("/api/publish-template/10", "user:specialist1");
        assertFalse(blocked.allowed());
        assertEquals(0, blocked.remainingTokens());
        assertTrue(blocked.retryAfterSeconds() >= 1);
        assertEquals(RefillType.INTERVALLY, blocked.refillType());
    }

    @Test
    void greedyRuleAppliesToOtherApiEndpointsAndIsolatesUsers() {
        for (int i = 0; i < 3; i++) {
            RateLimitResult res = rateLimitService.tryConsume("/api/other-resource", "user:alice");
            assertTrue(res.allowed());
            assertEquals(RefillType.GREEDY, res.refillType());
        }

        assertFalse(rateLimitService.tryConsume("/api/other-resource", "user:alice").allowed());
        assertTrue(rateLimitService.tryConsume("/api/other-resource", "user:bob").allowed());
    }

    @Test
    void disabledRateLimitAlwaysAllows() {
        properties.setEnabled(false);
        for (int i = 0; i < 10; i++) {
            assertTrue(rateLimitService.tryConsume("/api/publish-template/1", "user:admin").allowed());
        }
    }

    @Test
    void filterReturns429WithRetryHeadersWhenPublishLimitExceeded() throws Exception {
        TemplateCloneService cloneService = mock(TemplateCloneService.class);
        PublishController controller = new PublishController();
        ReflectionTestUtils.setField(controller, "cloneService", cloneService);

        MockMvc mockMvc = MockMvcBuilders.standaloneSetup(controller)
                .addFilters(new RateLimitFilter(rateLimitService))
                .setMessageConverters(new StringHttpMessageConverter(StandardCharsets.UTF_8))
                .build();

        for (int i = 0; i < 5; i++) {
            mockMvc.perform(post("/api/publish-template/1").header("X-Forwarded-For", "10.0.0.5"))
                    .andExpect(status().isOk())
                    .andExpect(header().string("X-Rate-Limit-Remaining", String.valueOf(4 - i)))
                    .andExpect(header().string("X-Rate-Limit-Policy", "publish-template;INTERVALLY"));
        }

        mockMvc.perform(post("/api/publish-template/1").header("X-Forwarded-For", "10.0.0.5"))
                .andExpect(status().isTooManyRequests())
                .andExpect(header().string("X-Rate-Limit-Remaining", "0"))
                .andExpect(header().exists("Retry-After"))
                .andExpect(header().exists("X-Rate-Limit-Retry-After-Seconds"));
    }
}
