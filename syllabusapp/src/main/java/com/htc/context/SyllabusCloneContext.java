package com.htc.context;

import com.htc.pojo.SyllabusesAssessment;
import com.htc.pojo.SyllabusesCourselearningoutcome;
import java.util.HashMap;
import java.util.Map;

public class SyllabusCloneContext {
    private final Map<SyllabusesCourselearningoutcome, SyllabusesCourselearningoutcome> cloIdMap = new HashMap<>();
    
    private final Map<SyllabusesAssessment, SyllabusesAssessment> assessmentIdMap = new HashMap<>();

    public void addCloMapping(SyllabusesCourselearningoutcome oldId, SyllabusesCourselearningoutcome newId) {
        getCloIdMap().put(oldId, newId);
    }

    public void addAssessmentMapping(SyllabusesAssessment oldId, SyllabusesAssessment newId) {
        getAssessmentIdMap().put(oldId, newId);
    }

    public Map<SyllabusesCourselearningoutcome, SyllabusesCourselearningoutcome> getCloIdMap() {
        return cloIdMap;
    }

    public Map<SyllabusesAssessment, SyllabusesAssessment> getAssessmentIdMap() {
        return assessmentIdMap;
    }
}
