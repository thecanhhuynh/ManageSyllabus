package com.htc.config;

import com.htc.service.RateLimitService;
import com.htc.service.RateLimitService.RateLimitResult;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.stereotype.Component;
import org.springframework.web.filter.OncePerRequestFilter;

/**
 * Filter chặn spam API bằng Bucket4j cho tất cả request khớp rule trong RateLimitProperties.
 * Chạy sau bước xác thực OAuth2 để ưu tiên định danh theo username, fallback theo Client IP.
 */
@Component
public class RateLimitFilter extends OncePerRequestFilter {

    private final RateLimitService rateLimitService;

    /**
     * Khởi tạo RateLimitFilter với RateLimitService.
     *
     * @param rateLimitService service kiểm tra và tiêu thụ token Bucket4j
     */
    public RateLimitFilter(RateLimitService rateLimitService) {
        this.rateLimitService = rateLimitService;
    }

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain filterChain) throws ServletException, IOException {
        if ("OPTIONS".equalsIgnoreCase(request.getMethod())) {
            filterChain.doFilter(request, response);
            return;
        }

        String clientKey = resolveClientKey(request);
        RateLimitResult result = rateLimitService.tryConsume(request.getRequestURI(), clientKey);
        if (result.allowed()) {
            attachAllowedHeaders(response, result);
            filterChain.doFilter(request, response);
            return;
        }

        writeTooManyRequestsResponse(response, result);
    }

    private void attachAllowedHeaders(HttpServletResponse response, RateLimitResult result) {
        if (result.remainingTokens() == Long.MAX_VALUE) {
            return;
        }
        response.setHeader("X-Rate-Limit-Remaining", String.valueOf(result.remainingTokens()));
        response.setHeader("X-Rate-Limit-Policy", result.ruleName() + ";" + result.refillType().name());
    }

    private void writeTooManyRequestsResponse(HttpServletResponse response, RateLimitResult result) throws IOException {
        response.setStatus(HttpStatus.TOO_MANY_REQUESTS.value());
        response.setCharacterEncoding(StandardCharsets.UTF_8.name());
        response.setContentType(MediaType.APPLICATION_JSON_VALUE);
        response.setHeader("X-Rate-Limit-Remaining", "0");
        response.setHeader("X-Rate-Limit-Retry-After-Seconds", String.valueOf(result.retryAfterSeconds()));
        response.setHeader("Retry-After", String.valueOf(result.retryAfterSeconds()));
        String body = String.format(
                "{\"error\":\"Quá nhiều yêu cầu. Vui lòng thử lại sau %d giây.\",\"retry_after_seconds\":%d,\"policy\":\"%s\"}",
                result.retryAfterSeconds(),
                result.retryAfterSeconds(),
                result.ruleName());
        response.getWriter().write(body);
    }

    private String resolveClientKey(HttpServletRequest request) {
        Authentication auth = SecurityContextHolder.getContext().getAuthentication();
        if (auth != null && auth.isAuthenticated() && auth.getName() != null && !"anonymousUser".equals(auth.getName())) {
            return "user:" + auth.getName();
        }
        String forwarded = request.getHeader("X-Forwarded-For");
        if (forwarded != null && !forwarded.isBlank()) {
            return "ip:" + forwarded.split(",")[0].trim();
        }
        String remoteAddr = request.getRemoteAddr();
        return "ip:" + (remoteAddr != null ? remoteAddr : "unknown");
    }
}
