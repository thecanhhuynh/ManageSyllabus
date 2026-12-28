package com.htc.plugin;

import com.htc.context.SyllabusCloneContext;
import com.htc.pojo.SyllabusesSyllabus;
import org.springframework.stereotype.Component;

@Component
public class RequirementSubjectPlugin implements ReferencePlugin{

    @Override
    public String getReferenceCode() {
        return "requirement_subject";
    }

    @Override
    public void processSpecificData(SyllabusesSyllabus oldSyllabus, SyllabusesSyllabus newSyllabus, 
                             SyllabusCloneContext context) {
        
    }
    
}
