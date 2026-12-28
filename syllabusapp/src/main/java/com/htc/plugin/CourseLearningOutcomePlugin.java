package com.htc.plugin;

import com.htc.context.SyllabusCloneContext;
import com.htc.pojo.SyllabusesSyllabus;
import org.springframework.stereotype.Component;

@Component
public class CourseLearningOutcomePlugin implements ReferencePlugin {

    @Override
    public String getReferenceCode() {
        return "course_learning_outcomes";
    }

    @Override
    public void processSpecificData(SyllabusesSyllabus oldSyllabus, SyllabusesSyllabus newSyllabus, 
                             SyllabusCloneContext context) {
    }

}
