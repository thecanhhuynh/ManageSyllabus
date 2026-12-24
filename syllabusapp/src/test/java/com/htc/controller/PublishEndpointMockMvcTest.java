package com.htc.controller;

import com.htc.service.TemplateCloneService;
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.http.converter.StringHttpMessageConverter;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;

import static org.hamcrest.Matchers.containsString;
import static org.mockito.Mockito.doNothing;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@ExtendWith(MockitoExtension.class)
class PublishEndpointMockMvcTest {

    private MockMvc mockMvc;

    @Mock
    private TemplateCloneService cloneService;

    @InjectMocks
    private PublishController publishController;

    @BeforeEach
    void setUp() {
        mockMvc = MockMvcBuilders.standaloneSetup(publishController)
                .setMessageConverters(new StringHttpMessageConverter(StandardCharsets.UTF_8))
                .build();
    }

    @Test
    void publishTemplate_whenValidId_shouldReturn200AndSuccessMessage() throws Exception {
        doNothing().when(cloneService).cloneOutlinesToNewTemplate(10L);

        mockMvc.perform(post("/api/publish-template/10"))
                .andExpect(status().isOk())
                .andExpect(content().string("Nhân bản đề cương thành công."));

        verify(cloneService).cloneOutlinesToNewTemplate(10L);
    }

    @Test
    void publishTemplate_whenZeroId_shouldReturn400WithoutCallingService() throws Exception {
        mockMvc.perform(post("/api/publish-template/0"))
                .andExpect(status().isBadRequest())
                .andExpect(content().string("Mã đề cương mẫu không hợp lệ."));

        verifyNoInteractions(cloneService);
    }

    @Test
    void publishTemplate_whenNegativeId_shouldReturn400WithoutCallingService() throws Exception {
        mockMvc.perform(post("/api/publish-template/-5"))
                .andExpect(status().isBadRequest())
                .andExpect(content().string("Mã đề cương mẫu không hợp lệ."));

        verifyNoInteractions(cloneService);
    }

    @Test
    void publishTemplate_whenNonNumericId_shouldReturn400WithoutCallingService() throws Exception {
        mockMvc.perform(post("/api/publish-template/abc"))
                .andExpect(status().isBadRequest());

        verifyNoInteractions(cloneService);
    }

    @Test
    void publishTemplate_whenServiceThrowsValidationMismatch_shouldReturn400WithMessage() throws Exception {
        doThrow(new RuntimeException("Lỗi nhân bản đề cương: Tổng số tiểu mục không khớp!"))
                .when(cloneService).cloneOutlinesToNewTemplate(25L);

        mockMvc.perform(post("/api/publish-template/25"))
                .andExpect(status().isBadRequest())
                .andExpect(content().string(containsString("Lỗi nhân bản đề cương:")));
    }

    @Test
    void publishTemplate_whenGetMethodUsed_shouldReturn405() throws Exception {
        mockMvc.perform(get("/api/publish-template/10"))
                .andExpect(status().isMethodNotAllowed());
    }

    @Test
    void publishTemplate_whenMissingApiPrefix_shouldReturn404() throws Exception {
        mockMvc.perform(post("/publish-template/10"))
                .andExpect(status().isNotFound());
    }
}
