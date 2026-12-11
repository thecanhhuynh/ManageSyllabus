package com.htc.context;

import com.htc.pojo.SyllabusesAssessment;
import com.htc.pojo.SyllabusesCourselearningoutcome;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertSame;
import static org.junit.jupiter.api.Assertions.assertTrue;

class SyllabusCloneContextTest {

    @Test
    void constructor_whenInitialized_shouldHaveEmptyMappingMaps() {
        SyllabusCloneContext context = new SyllabusCloneContext();

        assertTrue(context.getCloIdMap().isEmpty());
        assertTrue(context.getAssessmentIdMap().isEmpty());
    }

    @Test
    void addCloMapping_whenMappingAdded_shouldReturnMappedClo() {
        SyllabusCloneContext context = new SyllabusCloneContext();
        SyllabusesCourselearningoutcome oldClo = new SyllabusesCourselearningoutcome(1L);
        SyllabusesCourselearningoutcome newClo = new SyllabusesCourselearningoutcome(101L);

        context.addCloMapping(oldClo, newClo);

        assertEquals(1, context.getCloIdMap().size());
        assertSame(newClo, context.getCloIdMap().get(oldClo));
    }

    @Test
    void addAssessmentMapping_whenMappingAdded_shouldReturnMappedAssessment() {
        SyllabusCloneContext context = new SyllabusCloneContext();
        SyllabusesAssessment oldAss = new SyllabusesAssessment(2L);
        SyllabusesAssessment newAss = new SyllabusesAssessment(202L);

        context.addAssessmentMapping(oldAss, newAss);

        assertEquals(1, context.getAssessmentIdMap().size());
        assertSame(newAss, context.getAssessmentIdMap().get(oldAss));
    }

    @Test
    void getMapping_whenKeyIsNotMapped_shouldReturnNull() {
        SyllabusCloneContext context = new SyllabusCloneContext();
        SyllabusesCourselearningoutcome unknownClo = new SyllabusesCourselearningoutcome(999L);
        SyllabusesAssessment unknownAss = new SyllabusesAssessment(999L);

        assertNull(context.getCloIdMap().get(unknownClo));
        assertNull(context.getAssessmentIdMap().get(unknownAss));
    }

    @Test
    void addCloMapping_whenKeyAlreadyExists_shouldOverwriteWithLatestClo() {
        SyllabusCloneContext context = new SyllabusCloneContext();
        SyllabusesCourselearningoutcome oldClo = new SyllabusesCourselearningoutcome(1L);
        SyllabusesCourselearningoutcome firstNew = new SyllabusesCourselearningoutcome(10L);
        SyllabusesCourselearningoutcome secondNew = new SyllabusesCourselearningoutcome(20L);

        context.addCloMapping(oldClo, firstNew);
        context.addCloMapping(oldClo, secondNew);

        assertEquals(1, context.getCloIdMap().size());
        assertSame(secondNew, context.getCloIdMap().get(oldClo));
    }
}
