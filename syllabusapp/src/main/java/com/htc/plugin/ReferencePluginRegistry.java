package com.htc.plugin;

import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;
import org.springframework.stereotype.Component;

@Component
public class ReferencePluginRegistry {
    private final Map<String, ReferencePlugin> plugins;

    public ReferencePluginRegistry(List<ReferencePlugin> pluginList) {
        this.plugins = pluginList.stream().collect(Collectors.toMap(ReferencePlugin::getReferenceCode, p->p));
    }
    
    public ReferencePlugin get(String pluginCode) {
        return plugins.get(pluginCode);
    }
}
