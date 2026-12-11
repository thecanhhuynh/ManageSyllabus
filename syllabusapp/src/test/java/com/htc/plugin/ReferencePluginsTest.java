package com.htc.plugin;

import com.htc.context.SyllabusCloneContext;
import com.htc.pojo.SyllabusesAssessment;
import com.htc.pojo.SyllabusesCloploassociation;
import com.htc.pojo.SyllabusesCourselearningoutcome;
import com.htc.pojo.SyllabusesCourseobjective;
import com.htc.pojo.SyllabusesCourseobjectiveprogrammelearningoutcome;
import com.htc.pojo.SyllabusesMethod;
import com.htc.pojo.SyllabusesMethodcourselearningoutcome;
import com.htc.pojo.SyllabusesSyllabus;
import com.htc.pojo.SyllabusesSyllabuslearningmaterial;
import com.htc.pojo.SyllabusesTeachingsession;
import com.htc.pojo.SyllabusesTeachingsessionactivity;
import com.htc.pojo.SyllabusesTeachingsessionassessment;
import com.htc.pojo.SyllabusesTeachingsessioncourselearningoutcome;
import com.htc.pojo.SyllabusesTeachingsessionlearningmaterial;
import com.htc.repository.AssessmentRepository;
import com.htc.repository.CloPloRepo;
import com.htc.repository.CourseLearningOutcomeRepository;
import com.htc.repository.CourseObjectiveAndProgrammeLearningOutcomeRepository;
import com.htc.repository.CourseObjectiveRepository;
import com.htc.repository.MethodCloRepository;
import com.htc.repository.MethodRepository;
import com.htc.repository.SessionActivityRepository;
import com.htc.repository.SessionAssessmentRepository;
import com.htc.repository.SessionCloRepository;
import com.htc.repository.SessionMaterialRepository;
import com.htc.repository.SyllabusLearningMaterialRepository;
import com.htc.repository.TeachingSessionRepository;
import java.util.Collections;
import java.util.List;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertDoesNotThrow;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertSame;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class ReferencePluginsTest {

    @Mock private CourseObjectiveRepository coRepo;
    @Mock private CourseLearningOutcomeRepository cloRepo;
    @Mock private CourseObjectiveAndProgrammeLearningOutcomeRepository coPloRepo;
    @Mock private CloPloRepo cloPloRepo;
    @InjectMocks private CourseObjectivePlugin coPlugin;

    @Mock private SyllabusLearningMaterialRepository syllabusMaterialRepo;
    @InjectMocks private LearningMaterialPlugin learningMaterialPlugin;

    @Mock private AssessmentRepository assessmentRepo;
    @Mock private MethodRepository methodRepo;
    @Mock private MethodCloRepository methodCloRepo;
    @InjectMocks private AssessmentPlugin assessmentPlugin;

    @Mock private TeachingSessionRepository sessionRepo;
    @Mock private SessionActivityRepository sessionActivityRepo;
    @Mock private SessionCloRepository sessionCloRepo;
    @Mock private SessionAssessmentRepository sessionAssessmentRepo;
    @Mock private SessionMaterialRepository sessionMaterialRepo;
    @InjectMocks private TeachingSessionPlugin teachingSessionPlugin;

    @Test
    void get_whenAllEightPluginsRegistered_shouldResolveEachByCode() {
        CreditPlugin credit = new CreditPlugin();
        LecturerInfoPlugin lecturer = new LecturerInfoPlugin();
        RequirementSubjectPlugin reqSub = new RequirementSubjectPlugin();
        CourseLearningOutcomePlugin cloOnly = new CourseLearningOutcomePlugin();

        ReferencePluginRegistry registry = new ReferencePluginRegistry(
                List.of(credit, lecturer, reqSub, cloOnly, coPlugin, learningMaterialPlugin, assessmentPlugin, teachingSessionPlugin)
        );

        assertSame(credit, registry.get("credit"));
        assertSame(lecturer, registry.get("lecturer_info"));
        assertSame(reqSub, registry.get("requirement_subject"));
        assertSame(cloOnly, registry.get("course_learning_outcomes"));
        assertSame(coPlugin, registry.get("objective_outcomes"));
        assertSame(learningMaterialPlugin, registry.get("learning_material"));
        assertSame(assessmentPlugin, registry.get("assessment_method"));
        assertSame(teachingSessionPlugin, registry.get("teaching_sessions"));
    }

    @Test
    void get_whenPluginCodeUnknownOrNull_shouldReturnNull() {
        ReferencePluginRegistry registry = new ReferencePluginRegistry(List.of(new CreditPlugin()));
        assertNull(registry.get("non_existent"));
        assertNull(registry.get(null));
    }

    @Test
    void processSpecificData_whenCreditPluginInvoked_shouldExecuteSafely() {
        CreditPlugin plugin = new CreditPlugin();
        assertEquals("credit", plugin.getReferenceCode());
        assertDoesNotThrow(() -> plugin.processSpecificData(new SyllabusesSyllabus(1L), new SyllabusesSyllabus(2L), new SyllabusCloneContext()));
    }

    @Test
    void processSpecificData_whenCreditOldSyllabusIsNull_shouldExecuteSafely() {
        CreditPlugin plugin = new CreditPlugin();
        assertDoesNotThrow(() -> plugin.processSpecificData(null, new SyllabusesSyllabus(2L), new SyllabusCloneContext()));
    }

    @Test
    void processSpecificData_whenLecturerInfoPluginInvoked_shouldExecuteSafely() {
        LecturerInfoPlugin plugin = new LecturerInfoPlugin();
        assertEquals("lecturer_info", plugin.getReferenceCode());
        assertDoesNotThrow(() -> plugin.processSpecificData(new SyllabusesSyllabus(1L), new SyllabusesSyllabus(2L), new SyllabusCloneContext()));
    }

    @Test
    void processSpecificData_whenOldSyllabusHasNullLecturer_shouldExecuteSafely() {
        LecturerInfoPlugin plugin = new LecturerInfoPlugin();
        SyllabusesSyllabus oldSyl = new SyllabusesSyllabus(1L);
        oldSyl.setLecturerId(null);
        assertDoesNotThrow(() -> plugin.processSpecificData(oldSyl, new SyllabusesSyllabus(2L), new SyllabusCloneContext()));
    }

    @Test
    void processSpecificData_whenRequirementSubjectPluginInvoked_shouldExecuteSafely() {
        RequirementSubjectPlugin plugin = new RequirementSubjectPlugin();
        assertEquals("requirement_subject", plugin.getReferenceCode());
        assertDoesNotThrow(() -> plugin.processSpecificData(new SyllabusesSyllabus(1L), new SyllabusesSyllabus(2L), new SyllabusCloneContext()));
    }

    @Test
    void processSpecificData_whenRequirementContextIsNull_shouldExecuteSafely() {
        RequirementSubjectPlugin plugin = new RequirementSubjectPlugin();
        assertDoesNotThrow(() -> plugin.processSpecificData(new SyllabusesSyllabus(1L), new SyllabusesSyllabus(2L), null));
    }

    @Test
    void getReferenceCode_whenCourseObjectivePlugin_shouldReturnObjectiveOutcomes() {
        assertEquals("objective_outcomes", coPlugin.getReferenceCode());
    }

    @Test
    void processSpecificData_whenCourseObjectiveHasPlos_shouldCloneCoAndPloMappings() {
        SyllabusesSyllabus oldSyl = new SyllabusesSyllabus(1L);
        SyllabusesSyllabus newSyl = new SyllabusesSyllabus(2L);
        SyllabusesCourseobjective oldCo = new SyllabusesCourseobjective(10L);
        oldCo.setContent("CO1");
        oldCo.setPosition(1);
        when(coRepo.findBySyllabusIdId(1L)).thenReturn(List.of(oldCo));
        when(coRepo.save(any())).thenAnswer(inv -> {
            SyllabusesCourseobjective s = inv.getArgument(0);
            s.setId(110L);
            return s;
        });
        when(coPloRepo.findByCourseObjectiveIdId(10L)).thenReturn(List.of(
                new SyllabusesCourseobjectiveprogrammelearningoutcome(),
                new SyllabusesCourseobjectiveprogrammelearningoutcome()));
        when(cloRepo.findByCourseObjectiveIdId(10L)).thenReturn(Collections.emptyList());

        coPlugin.processSpecificData(oldSyl, newSyl, new SyllabusCloneContext());

        verify(coRepo).save(any());
        verify(coPloRepo).saveAll(any());
    }

    @Test
    void processSpecificData_whenCourseObjectiveHasClos_shouldCloneClosAndPopulateContext() {
        SyllabusesSyllabus oldSyl = new SyllabusesSyllabus(1L);
        SyllabusesSyllabus newSyl = new SyllabusesSyllabus(2L);
        SyllabusCloneContext context = new SyllabusCloneContext();
        SyllabusesCourseobjective oldCo = new SyllabusesCourseobjective(10L);
        when(coRepo.findBySyllabusIdId(1L)).thenReturn(List.of(oldCo));
        when(coRepo.save(any())).thenReturn(new SyllabusesCourseobjective(110L));
        when(coPloRepo.findByCourseObjectiveIdId(10L)).thenReturn(Collections.emptyList());

        SyllabusesCourselearningoutcome firstClo = new SyllabusesCourselearningoutcome(101L);
        SyllabusesCourselearningoutcome secondClo = new SyllabusesCourselearningoutcome(102L);
        when(cloRepo.findByCourseObjectiveIdId(10L)).thenReturn(List.of(firstClo, secondClo));
        when(cloRepo.save(any())).thenReturn(
                new SyllabusesCourselearningoutcome(201L),
                new SyllabusesCourselearningoutcome(202L));
        when(cloPloRepo.findByCloIdId(any())).thenReturn(Collections.emptyList());

        coPlugin.processSpecificData(oldSyl, newSyl, context);

        assertEquals(2, context.getCloIdMap().size());
        assertEquals(201L, context.getCloIdMap().get(firstClo).getId());
        assertEquals(202L, context.getCloIdMap().get(secondClo).getId());
    }

    @Test
    void processSpecificData_whenCloHasPloAssociations_shouldCloneCloPloMappings() {
        SyllabusesSyllabus oldSyl = new SyllabusesSyllabus(1L);
        SyllabusesSyllabus newSyl = new SyllabusesSyllabus(2L);
        SyllabusesCourseobjective oldCo = new SyllabusesCourseobjective(10L);
        when(coRepo.findBySyllabusIdId(1L)).thenReturn(List.of(oldCo));
        when(coRepo.save(any())).thenReturn(new SyllabusesCourseobjective(110L));
        when(coPloRepo.findByCourseObjectiveIdId(10L)).thenReturn(Collections.emptyList());

        SyllabusesCourselearningoutcome oldClo = new SyllabusesCourselearningoutcome(20L);
        when(cloRepo.findByCourseObjectiveIdId(10L)).thenReturn(List.of(oldClo));
        when(cloRepo.save(any())).thenReturn(new SyllabusesCourselearningoutcome(220L));
        SyllabusesCloploassociation firstAssociation = new SyllabusesCloploassociation();
        firstAssociation.setRating(3);
        SyllabusesCloploassociation secondAssociation = new SyllabusesCloploassociation();
        secondAssociation.setRating(2);
        when(cloPloRepo.findByCloIdId(20L)).thenReturn(List.of(firstAssociation, secondAssociation));

        coPlugin.processSpecificData(oldSyl, newSyl, new SyllabusCloneContext());

        verify(cloPloRepo).saveAll(any());
    }

    @Test
    void processSpecificData_whenCourseObjectiveHasNoChildren_shouldCloneCoOnly() {
        SyllabusesSyllabus oldSyl = new SyllabusesSyllabus(1L);
        SyllabusesSyllabus newSyl = new SyllabusesSyllabus(2L);
        when(coRepo.findBySyllabusIdId(1L)).thenReturn(List.of(new SyllabusesCourseobjective(10L)));
        when(coRepo.save(any())).thenReturn(new SyllabusesCourseobjective(110L));
        when(coPloRepo.findByCourseObjectiveIdId(10L)).thenReturn(Collections.emptyList());
        when(cloRepo.findByCourseObjectiveIdId(10L)).thenReturn(Collections.emptyList());

        coPlugin.processSpecificData(oldSyl, newSyl, new SyllabusCloneContext());

        verify(coPloRepo, never()).saveAll(any());
        verify(cloPloRepo, never()).saveAll(any());
    }

    @Test
    void getReferenceCode_whenCourseLearningOutcomePlugin_shouldReturnExpectedCode() {
        CourseLearningOutcomePlugin plugin = new CourseLearningOutcomePlugin();
        assertEquals("course_learning_outcomes", plugin.getReferenceCode());
    }

    @Test
    void processSpecificData_whenContextAlreadyHasClos_shouldNotDuplicateMappings() {
        CourseLearningOutcomePlugin plugin = new CourseLearningOutcomePlugin();
        SyllabusCloneContext ctx = new SyllabusCloneContext();
        ctx.addCloMapping(new SyllabusesCourselearningoutcome(1L), new SyllabusesCourselearningoutcome(2L));
        assertDoesNotThrow(() -> plugin.processSpecificData(new SyllabusesSyllabus(1L), new SyllabusesSyllabus(2L), ctx));
        assertEquals(1, ctx.getCloIdMap().size());
    }

    @Test
    void processSpecificData_whenContextIsEmpty_shouldExecuteSafely() {
        CourseLearningOutcomePlugin plugin = new CourseLearningOutcomePlugin();
        assertDoesNotThrow(() -> plugin.processSpecificData(new SyllabusesSyllabus(1L), new SyllabusesSyllabus(2L), new SyllabusCloneContext()));
    }

    @Test
    void processSpecificData_whenOldSyllabusHasTwoMaterials_shouldCloneBoth() {
        assertEquals("learning_material", learningMaterialPlugin.getReferenceCode());
        SyllabusesSyllabus oldSyl = new SyllabusesSyllabus(1L);
        SyllabusesSyllabus newSyl = new SyllabusesSyllabus(2L);
        when(syllabusMaterialRepo.findBySyllabusId(oldSyl)).thenReturn(List.of(
                new SyllabusesSyllabuslearningmaterial(),
                new SyllabusesSyllabuslearningmaterial()));

        learningMaterialPlugin.processSpecificData(oldSyl, newSyl, new SyllabusCloneContext());

        @SuppressWarnings("unchecked")
        ArgumentCaptor<List<SyllabusesSyllabuslearningmaterial>> captor = ArgumentCaptor.forClass(List.class);
        verify(syllabusMaterialRepo).saveAll(captor.capture());
        assertEquals(2, captor.getValue().size());
    }

    @Test
    void processSpecificData_whenOldSyllabusHasNoMaterials_shouldSkipSaveAll() {
        SyllabusesSyllabus oldSyl = new SyllabusesSyllabus(1L);
        SyllabusesSyllabus newSyl = new SyllabusesSyllabus(2L);
        when(syllabusMaterialRepo.findBySyllabusId(oldSyl)).thenReturn(Collections.emptyList());

        learningMaterialPlugin.processSpecificData(oldSyl, newSyl, new SyllabusCloneContext());

        verify(syllabusMaterialRepo, never()).saveAll(any());
    }

    @Test
    void getReferenceCode_whenAssessmentPlugin_shouldReturnAssessmentMethod() {
        assertEquals("assessment_method", assessmentPlugin.getReferenceCode());
    }

    @Test
    void processSpecificData_whenAssessmentHasTwoMethods_shouldCloneAllAndUpdateContext() {
        SyllabusesSyllabus oldSyl = new SyllabusesSyllabus(1L);
        SyllabusesSyllabus newSyl = new SyllabusesSyllabus(2L);
        SyllabusCloneContext context = new SyllabusCloneContext();
        SyllabusesAssessment oldAss = new SyllabusesAssessment(50L);
        when(assessmentRepo.findBySyllabusIdId(1L)).thenReturn(List.of(oldAss));
        when(assessmentRepo.save(any())).thenReturn(new SyllabusesAssessment(500L));
        when(methodRepo.findByAssessmentIdId(50L)).thenReturn(List.of(
                new SyllabusesMethod(40L), new SyllabusesMethod(41L)));
        when(methodRepo.save(any())).thenAnswer(inv -> inv.getArgument(0));
        when(methodCloRepo.findByMethodIdId(any())).thenReturn(Collections.emptyList());

        assessmentPlugin.processSpecificData(oldSyl, newSyl, context);

        assertEquals(500L, context.getAssessmentIdMap().get(oldAss).getId());
        verify(methodRepo, times(2)).save(any());
    }

    @Test
    void processSpecificData_whenMethodCloMappedInContext_shouldRemapToNewClo() {
        SyllabusesSyllabus oldSyl = new SyllabusesSyllabus(1L);
        SyllabusesSyllabus newSyl = new SyllabusesSyllabus(2L);
        SyllabusCloneContext context = new SyllabusCloneContext();
        SyllabusesCourselearningoutcome oldClo = new SyllabusesCourselearningoutcome(101L);
        SyllabusesCourselearningoutcome newClo = new SyllabusesCourselearningoutcome(201L);
        context.addCloMapping(oldClo, newClo);

        SyllabusesAssessment oldAss = new SyllabusesAssessment(30L);
        when(assessmentRepo.findBySyllabusIdId(1L)).thenReturn(List.of(oldAss));
        when(assessmentRepo.save(any())).thenReturn(new SyllabusesAssessment(330L));
        when(methodRepo.findByAssessmentIdId(30L)).thenReturn(List.of(new SyllabusesMethod(40L)));
        when(methodRepo.save(any())).thenReturn(new SyllabusesMethod(440L));

        SyllabusesMethodcourselearningoutcome oldMap = new SyllabusesMethodcourselearningoutcome();
        oldMap.setCloId(oldClo);
        when(methodCloRepo.findByMethodIdId(40L)).thenReturn(List.of(oldMap));

        assessmentPlugin.processSpecificData(oldSyl, newSyl, context);

        @SuppressWarnings("unchecked")
        ArgumentCaptor<List<SyllabusesMethodcourselearningoutcome>> captor = ArgumentCaptor.forClass(List.class);
        verify(methodCloRepo).saveAll(captor.capture());
        assertSame(newClo, captor.getValue().get(0).getCloId());
    }

    @Test
    void processSpecificData_whenMethodCloNotInContext_shouldFallbackToOldClo() {
        SyllabusesSyllabus oldSyl = new SyllabusesSyllabus(1L);
        SyllabusesSyllabus newSyl = new SyllabusesSyllabus(2L);
        SyllabusCloneContext emptyContext = new SyllabusCloneContext();
        SyllabusesCourselearningoutcome unmappedClo = new SyllabusesCourselearningoutcome(999L);

        when(assessmentRepo.findBySyllabusIdId(1L)).thenReturn(List.of(new SyllabusesAssessment(30L)));
        when(assessmentRepo.save(any())).thenReturn(new SyllabusesAssessment(330L));
        when(methodRepo.findByAssessmentIdId(30L)).thenReturn(List.of(new SyllabusesMethod(40L)));
        when(methodRepo.save(any())).thenReturn(new SyllabusesMethod(440L));

        SyllabusesMethodcourselearningoutcome oldMap = new SyllabusesMethodcourselearningoutcome();
        oldMap.setCloId(unmappedClo);
        when(methodCloRepo.findByMethodIdId(40L)).thenReturn(List.of(oldMap));

        assessmentPlugin.processSpecificData(oldSyl, newSyl, emptyContext);

        @SuppressWarnings("unchecked")
        ArgumentCaptor<List<SyllabusesMethodcourselearningoutcome>> captor = ArgumentCaptor.forClass(List.class);
        verify(methodCloRepo).saveAll(captor.capture());
        assertSame(unmappedClo, captor.getValue().get(0).getCloId());
    }

    @Test
    void processSpecificData_whenOldSyllabusHasMultipleSessions_shouldCloneAllSessions() {
        assertEquals("teaching_sessions", teachingSessionPlugin.getReferenceCode());
        SyllabusesSyllabus oldSyl = new SyllabusesSyllabus(1L);
        SyllabusesSyllabus newSyl = new SyllabusesSyllabus(2L);
        when(sessionRepo.findBySyllabusId(oldSyl)).thenReturn(List.of(
                new SyllabusesTeachingsession(1L), new SyllabusesTeachingsession(2L)));
        when(sessionRepo.save(any())).thenAnswer(inv -> inv.getArgument(0));
        when(sessionActivityRepo.findByTeachingSessionId(any())).thenReturn(Collections.emptyList());
        when(sessionCloRepo.findByTeachingSessionId(any())).thenReturn(Collections.emptyList());
        when(sessionAssessmentRepo.findByTeachingSessionId(any())).thenReturn(Collections.emptyList());
        when(sessionMaterialRepo.findByTeachingSessionId(any())).thenReturn(Collections.emptyList());

        teachingSessionPlugin.processSpecificData(oldSyl, newSyl, new SyllabusCloneContext());

        verify(sessionRepo, times(2)).save(any());
    }

    @Test
    void processSpecificData_whenSessionHasThreeActivities_shouldCloneAndPreserveHours() {
        SyllabusesSyllabus oldSyl = new SyllabusesSyllabus(1L);
        SyllabusesSyllabus newSyl = new SyllabusesSyllabus(2L);
        SyllabusesTeachingsession oldSession = new SyllabusesTeachingsession(50L);
        when(sessionRepo.findBySyllabusId(oldSyl)).thenReturn(List.of(oldSession));
        when(sessionRepo.save(any())).thenReturn(new SyllabusesTeachingsession(550L));

        SyllabusesTeachingsessionactivity offlineActivity = new SyllabusesTeachingsessionactivity();
        offlineActivity.setName("Offline");
        offlineActivity.setHours(3.0);
        SyllabusesTeachingsessionactivity onlineActivity = new SyllabusesTeachingsessionactivity();
        onlineActivity.setName("Online");
        onlineActivity.setHours(1.0);
        SyllabusesTeachingsessionactivity selfStudyActivity = new SyllabusesTeachingsessionactivity();
        selfStudyActivity.setName("Self-study");
        selfStudyActivity.setHours(6.0);
        when(sessionActivityRepo.findByTeachingSessionId(oldSession)).thenReturn(List.of(offlineActivity, onlineActivity, selfStudyActivity));
        when(sessionCloRepo.findByTeachingSessionId(oldSession)).thenReturn(Collections.emptyList());
        when(sessionAssessmentRepo.findByTeachingSessionId(oldSession)).thenReturn(Collections.emptyList());
        when(sessionMaterialRepo.findByTeachingSessionId(oldSession)).thenReturn(Collections.emptyList());

        teachingSessionPlugin.processSpecificData(oldSyl, newSyl, new SyllabusCloneContext());

        @SuppressWarnings("unchecked")
        ArgumentCaptor<List<SyllabusesTeachingsessionactivity>> captor = ArgumentCaptor.forClass(List.class);
        verify(sessionActivityRepo).saveAll(captor.capture());
        assertEquals(3, captor.getValue().size());
        assertEquals(3.0, captor.getValue().get(0).getHours());
    }

    @Test
    void processSpecificData_whenSessionCloMappedInContext_shouldRemapToNewClo() {
        SyllabusesSyllabus oldSyl = new SyllabusesSyllabus(1L);
        SyllabusesSyllabus newSyl = new SyllabusesSyllabus(2L);
        SyllabusCloneContext context = new SyllabusCloneContext();
        SyllabusesCourselearningoutcome oldClo = new SyllabusesCourselearningoutcome(101L);
        SyllabusesCourselearningoutcome newClo = new SyllabusesCourselearningoutcome(201L);
        context.addCloMapping(oldClo, newClo);

        SyllabusesTeachingsession oldSession = new SyllabusesTeachingsession(50L);
        when(sessionRepo.findBySyllabusId(oldSyl)).thenReturn(List.of(oldSession));
        when(sessionRepo.save(any())).thenReturn(new SyllabusesTeachingsession(550L));
        when(sessionActivityRepo.findByTeachingSessionId(oldSession)).thenReturn(Collections.emptyList());
        SyllabusesTeachingsessioncourselearningoutcome oldSClo = new SyllabusesTeachingsessioncourselearningoutcome();
        oldSClo.setCloId(oldClo);
        when(sessionCloRepo.findByTeachingSessionId(oldSession)).thenReturn(List.of(oldSClo));
        when(sessionAssessmentRepo.findByTeachingSessionId(oldSession)).thenReturn(Collections.emptyList());
        when(sessionMaterialRepo.findByTeachingSessionId(oldSession)).thenReturn(Collections.emptyList());

        teachingSessionPlugin.processSpecificData(oldSyl, newSyl, context);

        @SuppressWarnings("unchecked")
        ArgumentCaptor<List<SyllabusesTeachingsessioncourselearningoutcome>> captor = ArgumentCaptor.forClass(List.class);
        verify(sessionCloRepo).saveAll(captor.capture());
        assertSame(newClo, captor.getValue().get(0).getCloId());
    }

    @Test
    void processSpecificData_whenSessionHasAssessmentAndMaterial_shouldRemapAndClone() {
        SyllabusesSyllabus oldSyl = new SyllabusesSyllabus(1L);
        SyllabusesSyllabus newSyl = new SyllabusesSyllabus(2L);
        SyllabusCloneContext context = new SyllabusCloneContext();
        SyllabusesAssessment oldAss = new SyllabusesAssessment(50L);
        SyllabusesAssessment newAss = new SyllabusesAssessment(500L);
        context.addAssessmentMapping(oldAss, newAss);

        SyllabusesTeachingsession oldSession = new SyllabusesTeachingsession(50L);
        when(sessionRepo.findBySyllabusId(oldSyl)).thenReturn(List.of(oldSession));
        when(sessionRepo.save(any())).thenReturn(new SyllabusesTeachingsession(550L));
        when(sessionActivityRepo.findByTeachingSessionId(oldSession)).thenReturn(Collections.emptyList());
        when(sessionCloRepo.findByTeachingSessionId(oldSession)).thenReturn(Collections.emptyList());
        SyllabusesTeachingsessionassessment oldSAss = new SyllabusesTeachingsessionassessment();
        oldSAss.setAssessmentId(oldAss);
        when(sessionAssessmentRepo.findByTeachingSessionId(oldSession)).thenReturn(List.of(oldSAss));
        when(sessionMaterialRepo.findByTeachingSessionId(oldSession)).thenReturn(List.of(
                new SyllabusesTeachingsessionlearningmaterial()));

        teachingSessionPlugin.processSpecificData(oldSyl, newSyl, context);

        @SuppressWarnings("unchecked")
        ArgumentCaptor<List<SyllabusesTeachingsessionassessment>> assCaptor = ArgumentCaptor.forClass(List.class);
        verify(sessionAssessmentRepo).saveAll(assCaptor.capture());
        assertSame(newAss, assCaptor.getValue().get(0).getAssessmentId());
        verify(sessionMaterialRepo).saveAll(any());
    }

    @Test
    void processSpecificData_whenSessionHasNoChildren_shouldSaveSessionOnly() {
        SyllabusesSyllabus oldSyl = new SyllabusesSyllabus(1L);
        SyllabusesSyllabus newSyl = new SyllabusesSyllabus(2L);
        SyllabusesTeachingsession oldSession = new SyllabusesTeachingsession(50L);
        when(sessionRepo.findBySyllabusId(oldSyl)).thenReturn(List.of(oldSession));
        when(sessionRepo.save(any())).thenReturn(new SyllabusesTeachingsession(550L));
        when(sessionActivityRepo.findByTeachingSessionId(oldSession)).thenReturn(Collections.emptyList());
        when(sessionCloRepo.findByTeachingSessionId(oldSession)).thenReturn(Collections.emptyList());
        when(sessionAssessmentRepo.findByTeachingSessionId(oldSession)).thenReturn(Collections.emptyList());
        when(sessionMaterialRepo.findByTeachingSessionId(oldSession)).thenReturn(Collections.emptyList());

        teachingSessionPlugin.processSpecificData(oldSyl, newSyl, new SyllabusCloneContext());

        verify(sessionRepo).save(any());
        verify(sessionActivityRepo, never()).saveAll(any());
        verify(sessionCloRepo, never()).saveAll(any());
        verify(sessionAssessmentRepo, never()).saveAll(any());
        verify(sessionMaterialRepo, never()).saveAll(any());
    }
}
