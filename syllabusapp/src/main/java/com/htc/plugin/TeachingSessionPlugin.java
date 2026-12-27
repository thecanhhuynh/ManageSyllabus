package com.htc.plugin;

import com.htc.context.SyllabusCloneContext;
import com.htc.pojo.SyllabusesSyllabus;
import com.htc.pojo.SyllabusesTeachingsession;
import com.htc.pojo.SyllabusesTeachingsessionactivity;
import com.htc.pojo.SyllabusesTeachingsessionassessment;
import com.htc.pojo.SyllabusesTeachingsessioncourselearningoutcome;
import com.htc.pojo.SyllabusesTeachingsessionlearningmaterial;
import com.htc.repository.SessionActivityRepository;
import com.htc.repository.SessionAssessmentRepository;
import com.htc.repository.SessionCloRepository;
import com.htc.repository.SessionMaterialRepository;
import com.htc.repository.TeachingSessionRepository;
import java.util.Date;
import java.util.List;
import java.util.stream.Collectors;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.stereotype.Component;

@Component
public class TeachingSessionPlugin implements ReferencePlugin {

    @Autowired
    private TeachingSessionRepository sessionRepo;
    @Autowired
    private SessionActivityRepository sessionActivityRepo;
    @Autowired
    private SessionCloRepository sessionCloRepo;
    @Autowired
    private SessionAssessmentRepository sessionAssessmentRepo;
    @Autowired
    private SessionMaterialRepository sessionMaterialRepo;

    @Override
    public String getReferenceCode() {
        return "teaching_sessions";
    }

    @Override
    public void processSpecificData(
            SyllabusesSyllabus oldSyllabus,
            SyllabusesSyllabus newSyllabus,
            SyllabusCloneContext context) {

        List<SyllabusesTeachingsession> oldSessions = sessionRepo.findBySyllabusId(oldSyllabus);

        for (SyllabusesTeachingsession oldSession : oldSessions) {
            SyllabusesTeachingsession newSession = new SyllabusesTeachingsession();
            newSession.setSyllabusId(newSyllabus);
            newSession.setScheduleGroupId(oldSession.getScheduleGroupId());
            newSession.setSessionNo(oldSession.getSessionNo());
            newSession.setContent(oldSession.getContent());

            newSession = sessionRepo.save(newSession);

            cloneSessionActivities(oldSession, newSession);
            cloneSessionCLOs(oldSession, newSession, context);
            cloneSessionAssessments(oldSession, newSession, context);
            cloneSessionMaterials(oldSession, newSession);
        }
    }

    private void cloneSessionActivities(SyllabusesTeachingsession oldSession, SyllabusesTeachingsession newSession) {
        List<SyllabusesTeachingsessionactivity> oldList = sessionActivityRepo.findByTeachingSessionId(oldSession);
        if (oldList.isEmpty()) {
            return;
        }
        Date now = new Date();
        var newList = oldList.stream().map(old -> {
            var obj = new SyllabusesTeachingsessionactivity();
            obj.setTeachingSessionId(newSession);
            obj.setName(old.getName());
            obj.setContent(old.getContent());
            obj.setHours(old.getHours());
            obj.setPosition(old.getPosition());
            obj.setCreatedDate(now);
            return obj;
        }).collect(Collectors.toList());
        sessionActivityRepo.saveAll(newList);
    }

    private void cloneSessionCLOs(
            SyllabusesTeachingsession oldSession,
            SyllabusesTeachingsession newSession,
            SyllabusCloneContext context) {
        List<SyllabusesTeachingsessioncourselearningoutcome> oldList = sessionCloRepo.findByTeachingSessionId(oldSession);
        if (oldList.isEmpty()) {
            return;
        }
        var newList = oldList.stream().map(old -> {
            var obj = new SyllabusesTeachingsessioncourselearningoutcome();
            obj.setTeachingSessionId(newSession);
            obj.setCloId(context.getCloIdMap().getOrDefault(old.getCloId(), old.getCloId()));
            return obj;
        }).collect(Collectors.toList());
        sessionCloRepo.saveAll(newList);
    }

    private void cloneSessionAssessments(
            SyllabusesTeachingsession oldSession,
            SyllabusesTeachingsession newSession,
            SyllabusCloneContext context) {
        List<SyllabusesTeachingsessionassessment> oldList = sessionAssessmentRepo.findByTeachingSessionId(oldSession);
        if (oldList.isEmpty()) {
            return;
        }
        var newList = oldList.stream().map(old -> {
            var obj = new SyllabusesTeachingsessionassessment();
            obj.setTeachingSessionId(newSession);
            obj.setAssessmentId(context.getAssessmentIdMap().getOrDefault(old.getAssessmentId(), old.getAssessmentId()));
            return obj;
        }).collect(Collectors.toList());
        sessionAssessmentRepo.saveAll(newList);
    }

    private void cloneSessionMaterials(SyllabusesTeachingsession oldSession, SyllabusesTeachingsession newSession) {
        List<SyllabusesTeachingsessionlearningmaterial> oldList = sessionMaterialRepo.findByTeachingSessionId(oldSession);
        if (oldList.isEmpty()) {
            return;
        }
        var newList = oldList.stream().map(old -> {
            var obj = new SyllabusesTeachingsessionlearningmaterial();
            obj.setTeachingSessionId(newSession);
            obj.setLearningMaterialId(old.getLearningMaterialId());
            return obj;
        }).collect(Collectors.toList());
        sessionMaterialRepo.saveAll(newList);
    }
}
