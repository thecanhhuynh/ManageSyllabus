package com.htc.service;

import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import com.htc.config.RateLimitProperties;
import com.htc.config.RateLimitProperties.RefillType;
import com.htc.config.RateLimitProperties.Rule;
import io.github.bucket4j.Bandwidth;
import io.github.bucket4j.Bucket;
import io.github.bucket4j.ConsumptionProbe;
import java.time.Duration;
import java.util.concurrent.TimeUnit;
import org.springframework.stereotype.Service;
import org.springframework.util.AntPathMatcher;

@Service
public class RateLimitService {

    private static final long NANOS_PER_SECOND = 1_000_000_000L;

    private final RateLimitProperties properties;
    private final Cache<String, Bucket> bucketCache;
    private final AntPathMatcher pathMatcher = new AntPathMatcher();

    public record RateLimitResult(
            boolean allowed,
            long remainingTokens,
            long retryAfterSeconds,
            String ruleName,
            RefillType refillType) {
    }

    public RateLimitService(RateLimitProperties properties) {
        this.properties = properties;
        this.bucketCache = Caffeine.newBuilder()
                .maximumSize(Math.max(100, properties.getCacheMaxSize()))
                .expireAfterAccess(Math.max(1, properties.getCacheExpireMinutes()), TimeUnit.MINUTES)
                .build();
    }

    public RateLimitResult tryConsume(String requestPath, String clientKey) {
        if (!properties.isEnabled()) {
            return new RateLimitResult(true, Long.MAX_VALUE, 0, "disabled", RefillType.GREEDY);
        }
        Rule rule = resolveRule(requestPath);
        if (rule == null) {
            return new RateLimitResult(true, Long.MAX_VALUE, 0, "unmatched", RefillType.GREEDY);
        }

        String cacheKey = rule.getName() + ":" + clientKey;
        Bucket bucket = bucketCache.get(cacheKey, k -> buildBucket(rule));
        ConsumptionProbe probe = bucket.tryConsumeAndReturnRemaining(1);

        if (probe.isConsumed()) {
            return new RateLimitResult(
                    true, probe.getRemainingTokens(), 0, rule.getName(), rule.getRefillType());
        }
        long waitSeconds = Math.max(1L, (probe.getNanosToWaitForRefill() + NANOS_PER_SECOND - 1) / NANOS_PER_SECOND);
        return new RateLimitResult(false, 0, waitSeconds, rule.getName(), rule.getRefillType());
    }

    public Rule resolveRule(String requestPath) {
        if (requestPath == null || properties.getRules() == null) {
            return null;
        }
        for (Rule rule : properties.getRules()) {
            if (rule.getPathPattern() != null && pathMatcher.match(rule.getPathPattern(), requestPath)) {
                return rule;
            }
        }
        return null;
    }

    public void clearCache() {
        bucketCache.invalidateAll();
    }

    private Bucket buildBucket(Rule rule) {
        Duration period = Duration.ofSeconds(Math.max(1, rule.getRefillPeriodSeconds()));
        long capacity = Math.max(1, rule.getCapacity());
        long tokens = Math.max(1, rule.getRefillTokens());

        Bandwidth limit = rule.getRefillType() == RefillType.INTERVALLY
                ? Bandwidth.builder().capacity(capacity).refillIntervally(tokens, period).build()
                : Bandwidth.builder().capacity(capacity).refillGreedy(tokens, period).build();

        return Bucket.builder().addLimit(limit).build();
    }
}
