/*
 * Click nbfs://nbhost/SystemFileSystem/Templates/Licenses/license-default.txt to change this license
 * Click nbfs://nbhost/SystemFileSystem/Templates/Classes/Class.java to edit this template
 */
package com.htc.config;

import com.htc.pojo.SyllabusesUser;
import com.htc.repository.UserRepository;
import java.util.ArrayList;
import java.util.List;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticationException;
import org.springframework.security.oauth2.core.OAuth2Error;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.SpringOpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.web.authentication.BearerTokenAuthenticationFilter;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.CorsConfigurationSource;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;
import org.springframework.web.servlet.config.annotation.EnableWebMvc;

/**
 * Cấu hình bảo mật và phân quyền tập trung cho Spring Boot Resource Server.
 */
@Configuration
@EnableWebMvc
public class SecurityConfig {

    /**
     * Cấu hình SecurityFilterChain với xác thực OAuth2 opaque token và phân quyền theo URL.
     *
     * @param http đối tượng cấu hình HttpSecurity
     * @return SecurityFilterChain đã cấu hình
     * @throws Exception nếu cấu hình thất bại
     */
    @Bean
    public SecurityFilterChain filterChain(HttpSecurity http, RateLimitFilter rateLimitFilter) throws Exception {
        http
            .csrf(csrf -> csrf.disable())
            .cors(Customizer.withDefaults())
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/actuator/health", "/actuator/prometheus").permitAll()
                .requestMatchers("/api/publish-template/**").hasAnyAuthority("admin", "specialist")
                .anyRequest().authenticated()
            )
            .oauth2ResourceServer(oauth2 -> oauth2
                .opaqueToken(Customizer.withDefaults())
            )
            .addFilterAfter(rateLimitFilter, BearerTokenAuthenticationFilter.class);
        return http.build();
    }

    /**
     * Tạo OpaqueTokenIntrospector kiểm tra token qua Django và nạp quyền từ bảng user.
     *
     * @param introspectionUri URL endpoint introspect của Django OAuth2
     * @param clientId OAuth2 client ID
     * @param clientSecret OAuth2 client secret
     * @param userRepository repository truy vấn SyllabusesUser
     * @return OpaqueTokenIntrospector đã gắn authorities theo user_role
     */
    @Bean
    public OpaqueTokenIntrospector opaqueTokenIntrospector(
            @Value("${spring.security.oauth2.resourceserver.opaque-token.introspection-uri}") String introspectionUri,
            @Value("${spring.security.oauth2.resourceserver.opaque-token.client-id}") String clientId,
            @Value("${spring.security.oauth2.resourceserver.opaque-token.client-secret}") String clientSecret,
            UserRepository userRepository) {
        OpaqueTokenIntrospector delegate = SpringOpaqueTokenIntrospector
                .withIntrospectionUri(introspectionUri)
                .clientId(clientId)
                .clientSecret(clientSecret)
                .build();
        return token -> enrichAuthorities(delegate.introspect(token), userRepository);
    }

    OAuth2AuthenticatedPrincipal enrichAuthorities(
            OAuth2AuthenticatedPrincipal principal,
            UserRepository userRepository) {
        String username = principal.getAttribute("username");
        if (username == null || username.isBlank()) {
            username = principal.getName();
        }
        SyllabusesUser user = userRepository.findByUsername(username)
                .orElseThrow(() -> new OAuth2AuthenticationException(new OAuth2Error("invalid_token")));
        if (!user.getIsActive()) {
            throw new OAuth2AuthenticationException(new OAuth2Error("invalid_token"));
        }

        List<GrantedAuthority> authorities = new ArrayList<>(principal.getAuthorities());
        if (user.getUserRole() != null && !user.getUserRole().isBlank()) {
            authorities.add(new SimpleGrantedAuthority(user.getUserRole()));
        }
        if (user.getIsSuperuser()) {
            authorities.add(new SimpleGrantedAuthority("admin"));
        }
        return new DefaultOAuth2AuthenticatedPrincipal(principal.getName(), principal.getAttributes(), authorities);
    }

    /**
     * Cấu hình CORS cho phép ứng dụng Frontend gọi API.
     *
     * @return CorsConfigurationSource
     */
    @Bean
    public CorsConfigurationSource corsConfigurationSource() {

        CorsConfiguration config = new CorsConfiguration();

        config.setAllowedOrigins(List.of("http://localhost:3000"));
        config.setAllowedMethods(List.of("GET", "POST", "PUT", "DELETE", "OPTIONS"));
        config.setAllowedHeaders(List.of("Authorization", "Content-Type"));
        config.setExposedHeaders(List.of("Authorization"));
        config.setAllowCredentials(true);

        UrlBasedCorsConfigurationSource source = new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/**", config);

        return source;
    }
}
