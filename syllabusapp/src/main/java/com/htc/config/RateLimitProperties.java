package com.htc.config;

import java.util.ArrayList;
import java.util.List;
import lombok.Getter;
import lombok.Setter;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.stereotype.Component;

/**
 * Cấu hình Rate Limit bằng Bucket4j (hỗ trợ 2 chế độ nạp token: GREEDY và INTERVALLY).
 */
@Getter
@Setter
@Component
@ConfigurationProperties(prefix = "rate-limit")
public class RateLimitProperties {

    /**
     * Chiến lược nạp token của Bucket4j.
     */
    public enum RefillType {
        GREEDY,
        INTERVALLY
    }

    private boolean enabled = true;
    private long cacheMaxSize = 10000;
    private long cacheExpireMinutes = 15;
    private List<Rule> rules = new ArrayList<>();

    /**
     * Định nghĩa một quy tắc giới hạn tần suất cho nhóm endpoint theo Ant path pattern.
     */
    @Getter
    @Setter
    public static class Rule {
        private String name = "default";
        private String pathPattern = "/api/**";
        private RefillType refillType = RefillType.GREEDY;
        private long capacity = 60;
        private long refillTokens = 60;
        private long refillPeriodSeconds = 60;
    }
}
