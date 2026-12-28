package com.htc.strategy;

import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;
import org.springframework.stereotype.Component;

@Component
public class CustomSubRegistry {
    private final Map<String, CustomSubSectionStrategy> strategies;

    public CustomSubRegistry(List<CustomSubSectionStrategy> strategyList) {
        this.strategies = strategyList.stream()
                .collect(Collectors.toMap(CustomSubSectionStrategy::getType, s -> s));
    }

    public CustomSubSectionStrategy get(String type) {
        return strategies.get(type);
    }
}
