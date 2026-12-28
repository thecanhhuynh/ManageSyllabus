package com.htc.service;

import com.htc.context.SyllabusCloneContext;
import com.htc.plugin.ReferencePlugin;
import com.htc.plugin.ReferencePluginRegistry;
import com.htc.pojo.SyllabusesMainsection;
import com.htc.pojo.SyllabusesSubsection;
import com.htc.pojo.SyllabusesSyllabus;
import com.htc.pojo.SyllabusesTemplatemainsection;
import com.htc.pojo.SyllabusesTemplatesubsection;
import com.htc.pojo.SyllabusesTemplatesyllabus;
import com.htc.pojo.SyllabusesTrainingprogramsyllabus;
import com.htc.repository.MainSectionRepository;
import com.htc.repository.ReferenceSubSectionRepository;
import com.htc.repository.SelectionSubSectionRepository;
import com.htc.repository.SubSectionRepository;
import com.htc.repository.SyllabusRepository;
import com.htc.repository.TableSubSectionRepository;
import com.htc.repository.TemplateMainSectionRepository;
import com.htc.repository.TemplateSubSectionRepository;
import com.htc.repository.TemplateSyllabusRepository;
import com.htc.repository.TextSubSectionRepository;
import com.htc.strategy.CustomSubRegistry;
import com.htc.strategy.CustomSubSectionStrategy;
import java.util.Collections;
import java.util.List;
import java.util.Optional;
import java.util.Set;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class TemplateCloneServiceTest {

    @Mock private SyllabusRepository syllabusRepo;
    @Mock private TemplateMainSectionRepository templateMainRepo;
    @Mock private TemplateSyllabusRepository templateRepo;
    @Mock private TemplateSubSectionRepository templateSubRepo;
    @Mock private SubSectionRepository subSectionRepo;
    @Mock private MainSectionRepository mainSectionRepo;
    @Mock private CustomSubRegistry customSubRegistry;
    @Mock private ReferencePluginRegistry pluginRegistry;
    @Mock private TextSubSectionRepository textSubSectionRepo;
    @Mock private SelectionSubSectionRepository selectionSubSectionRepo;
    @Mock private TableSubSectionRepository tableSubSectionRepo;
    @Mock private ReferenceSubSectionRepository referenceSubSectionRepo;

    @InjectMocks
    private TemplateCloneService cloneService;

    private SyllabusesTemplatesyllabus buildTemplate(Long id, String name, SyllabusesTemplatesyllabus parent) {
        SyllabusesTemplatesyllabus tpl = new SyllabusesTemplatesyllabus(id);
        tpl.setName(name);
        tpl.setVersion("2.0");
        tpl.setParentId(parent);
        tpl.setIsActive(false);
        return tpl;
    }

    private void stubSavePassThrough() {
        when(syllabusRepo.save(any(SyllabusesSyllabus.class))).thenAnswer(inv -> {
            SyllabusesSyllabus s = inv.getArgument(0);
            if (s.getId() == null) {
                s.setId(500L);
            }
            return s;
        });
        when(mainSectionRepo.save(any(SyllabusesMainsection.class))).thenAnswer(inv -> {
            SyllabusesMainsection m = inv.getArgument(0);
            m.setId(600L);
            return m;
        });
        when(subSectionRepo.save(any(SyllabusesSubsection.class))).thenAnswer(inv -> {
            SyllabusesSubsection s = inv.getArgument(0);
            s.setId(700L);
            return s;
        });
    }

    private SyllabusesTemplatesubsection buildSingleSubScenario(String subType) {
        SyllabusesTemplatesyllabus oldTpl = buildTemplate(1L, "V1", null);
        SyllabusesTemplatesyllabus newTpl = buildTemplate(2L, "V2", oldTpl);
        when(templateRepo.findById(2L)).thenReturn(Optional.of(newTpl));
        when(templateRepo.findById(1L)).thenReturn(Optional.of(oldTpl));

        SyllabusesTemplatemainsection tplSec = new SyllabusesTemplatemainsection(10L);
        tplSec.setCode("SEC_1");
        when(templateMainRepo.findByTemplateIdOrderByPositionAsc(newTpl)).thenReturn(List.of(tplSec));

        SyllabusesSyllabus oldSyl = new SyllabusesSyllabus(100L);
        oldSyl.setName("CS101");
        when(syllabusRepo.findByTemplateId(oldTpl)).thenReturn(List.of(oldSyl));
        when(mainSectionRepo.findBySyllabusId(oldSyl)).thenReturn(Collections.emptyList());

        SyllabusesTemplatesubsection tplSub = new SyllabusesTemplatesubsection(41L);
        tplSub.setCode("SUB_1");
        tplSub.setType(subType);
        when(templateSubRepo.findByMainSectionId(tplSec)).thenReturn(List.of(tplSub));
        stubSavePassThrough();
        return tplSub;
    }

    @Test
    void cloneOutlinesToNewTemplate_whenTemplateNotFound_shouldThrowRuntimeException() {
        when(templateRepo.findById(99L)).thenReturn(Optional.empty());

        RuntimeException ex = assertThrows(RuntimeException.class,
                () -> cloneService.cloneOutlinesToNewTemplate(99L));

        assertEquals("Không tìm thấy đề cương mẫu hiện tại.", ex.getMessage());
    }

    @Test
    void cloneOutlinesToNewTemplate_whenTemplateHasNoParent_shouldActivateAndReturnEarly() {
        SyllabusesTemplatesyllabus current = buildTemplate(1L, "V1", null);
        when(templateRepo.findById(1L)).thenReturn(Optional.of(current));

        cloneService.cloneOutlinesToNewTemplate(1L);

        assertTrue(current.getIsActive());
        verify(templateRepo).save(current);
        verify(syllabusRepo, never()).findByTemplateId(any());
    }

    @Test
    void cloneOutlinesToNewTemplate_whenParentHasNoSyllabuses_shouldCompleteWithoutSaving() {
        SyllabusesTemplatesyllabus oldTpl = buildTemplate(1L, "V1", null);
        SyllabusesTemplatesyllabus newTpl = buildTemplate(2L, "V2", oldTpl);
        when(templateRepo.findById(2L)).thenReturn(Optional.of(newTpl));
        when(templateRepo.findById(1L)).thenReturn(Optional.of(oldTpl));
        when(templateMainRepo.findByTemplateIdOrderByPositionAsc(newTpl)).thenReturn(Collections.emptyList());
        when(syllabusRepo.findByTemplateId(oldTpl)).thenReturn(Collections.emptyList());

        cloneService.cloneOutlinesToNewTemplate(2L);

        verify(syllabusRepo, never()).save(any());
    }

    @Test
    void cloneOutlinesToNewTemplate_whenTemplateHasZeroMainSections_shouldCloneSyllabusWithoutSections() {
        SyllabusesTemplatesyllabus oldTpl = buildTemplate(1L, "V1", null);
        SyllabusesTemplatesyllabus newTpl = buildTemplate(2L, "V2", oldTpl);
        when(templateRepo.findById(2L)).thenReturn(Optional.of(newTpl));
        when(templateRepo.findById(1L)).thenReturn(Optional.of(oldTpl));
        when(templateMainRepo.findByTemplateIdOrderByPositionAsc(newTpl)).thenReturn(Collections.emptyList());

        SyllabusesSyllabus oldSyl = new SyllabusesSyllabus(100L);
        oldSyl.setName("CS101");
        oldSyl.setRevision(3);
        when(syllabusRepo.findByTemplateId(oldTpl)).thenReturn(List.of(oldSyl));
        when(syllabusRepo.save(any())).thenAnswer(inv -> inv.getArgument(0));
        when(mainSectionRepo.findBySyllabusId(oldSyl)).thenReturn(Collections.emptyList());
        when(subSectionRepo.countBySyllabus(any())).thenReturn(0L);
        when(textSubSectionRepo.countBySyllabus(any())).thenReturn(0L);
        when(selectionSubSectionRepo.countBySyllabus(any())).thenReturn(0L);
        when(tableSubSectionRepo.countBySyllabus(any())).thenReturn(0L);
        when(referenceSubSectionRepo.countBySyllabus(any())).thenReturn(0L);

        cloneService.cloneOutlinesToNewTemplate(2L);

        verify(mainSectionRepo, never()).save(any());
    }

    @Test
    void cloneOutlinesToNewTemplate_whenParentTemplateNotFound_shouldThrowRuntimeException() {
        SyllabusesTemplatesyllabus missingParent = buildTemplate(1L, "V1", null);
        SyllabusesTemplatesyllabus current = buildTemplate(2L, "V2", missingParent);
        when(templateRepo.findById(2L)).thenReturn(Optional.of(current));
        when(templateRepo.findById(1L)).thenReturn(Optional.empty());

        RuntimeException ex = assertThrows(RuntimeException.class,
                () -> cloneService.cloneOutlinesToNewTemplate(2L));

        assertEquals("Không tìm thấy đề cương mẫu gốc trước đó.", ex.getMessage());
    }

    @Test
    void cloneOutlinesToNewTemplate_whenTemplateHasExistingAndNewSubSections_shouldCloneAndInitAll() {
        SyllabusesTemplatesyllabus oldTpl = buildTemplate(1L, "V1", null);
        SyllabusesTemplatesyllabus newTpl = buildTemplate(2L, "V2", oldTpl);
        when(templateRepo.findById(2L)).thenReturn(Optional.of(newTpl));
        when(templateRepo.findById(1L)).thenReturn(Optional.of(oldTpl));

        SyllabusesTemplatemainsection tplSec = new SyllabusesTemplatemainsection(10L);
        tplSec.setName("Mục 1");
        tplSec.setCode("SEC_1");
        tplSec.setPosition(1);
        when(templateMainRepo.findByTemplateIdOrderByPositionAsc(newTpl)).thenReturn(List.of(tplSec));

        SyllabusesSyllabus oldSyl = new SyllabusesSyllabus(100L);
        oldSyl.setName("CS101");
        oldSyl.setRevision(null);
        SyllabusesTrainingprogramsyllabus tpLink = new SyllabusesTrainingprogramsyllabus();
        oldSyl.setSyllabusesTrainingprogramsyllabusSet(Set.of(tpLink));
        when(syllabusRepo.findByTemplateId(oldTpl)).thenReturn(List.of(oldSyl));

        SyllabusesMainsection oldSec = new SyllabusesMainsection(20L);
        oldSec.setCode("SEC_1");
        when(mainSectionRepo.findBySyllabusId(oldSyl)).thenReturn(List.of(oldSec));

        SyllabusesSubsection oldTextSub = new SyllabusesSubsection(31L);
        oldTextSub.setCode("SUB_TEXT");
        oldTextSub.setType("text");
        SyllabusesSubsection oldRefSub = new SyllabusesSubsection(32L);
        oldRefSub.setCode("objective_outcomes");
        oldRefSub.setType("reference");
        SyllabusesSubsection nullCodeSub = new SyllabusesSubsection(33L);
        nullCodeSub.setCode(null);
        when(subSectionRepo.findByMainSectionId(oldSec)).thenReturn(List.of(oldTextSub, oldRefSub, nullCodeSub));

        SyllabusesTemplatesubsection tplText = new SyllabusesTemplatesubsection(41L);
        tplText.setName("Mô tả");
        tplText.setCode("SUB_TEXT");
        tplText.setType("text");
        tplText.setPosition(1);

        SyllabusesTemplatesubsection tplRef = new SyllabusesTemplatesubsection(42L);
        tplRef.setName("Mục tiêu");
        tplRef.setCode("objective_outcomes");
        tplRef.setType("reference");
        tplRef.setPosition(2);

        SyllabusesTemplatesubsection tplNewTable = new SyllabusesTemplatesubsection(43L);
        tplNewTable.setName("Bảng mới");
        tplNewTable.setCode("SUB_NEW_TABLE");
        tplNewTable.setType("table");
        tplNewTable.setPosition(3);

        when(templateSubRepo.findByMainSectionId(tplSec)).thenReturn(List.of(tplText, tplRef, tplNewTable));

        CustomSubSectionStrategy textStrategy = mock(CustomSubSectionStrategy.class);
        CustomSubSectionStrategy refStrategy = mock(CustomSubSectionStrategy.class);
        CustomSubSectionStrategy tableStrategy = mock(CustomSubSectionStrategy.class);
        ReferencePlugin coPlugin = mock(ReferencePlugin.class);

        when(customSubRegistry.get("text")).thenReturn(textStrategy);
        when(customSubRegistry.get("reference")).thenReturn(refStrategy);
        when(customSubRegistry.get("table")).thenReturn(tableStrategy);
        when(pluginRegistry.get("objective_outcomes")).thenReturn(coPlugin);

        stubSavePassThrough();
        when(subSectionRepo.countBySyllabus(any())).thenReturn(3L);
        when(textSubSectionRepo.countBySyllabus(any())).thenReturn(1L);
        when(selectionSubSectionRepo.countBySyllabus(any())).thenReturn(0L);
        when(tableSubSectionRepo.countBySyllabus(any())).thenReturn(1L);
        when(referenceSubSectionRepo.countBySyllabus(any())).thenReturn(1L);

        cloneService.cloneOutlinesToNewTemplate(2L);

        verify(textStrategy).cloneData(eq(31L), eq(41L), any(SyllabusesSubsection.class));
        verify(coPlugin).processSpecificData(eq(oldSyl), any(SyllabusesSyllabus.class), any(SyllabusCloneContext.class));
        verify(refStrategy).cloneData(eq(32L), any(SyllabusesSubsection.class));
        verify(tableStrategy).initNewData(eq(43L), any(SyllabusesSubsection.class));

        ArgumentCaptor<SyllabusesSyllabus> sylCaptor = ArgumentCaptor.forClass(SyllabusesSyllabus.class);
        verify(syllabusRepo, times(2)).save(sylCaptor.capture());
        SyllabusesSyllabus savedNew = sylCaptor.getAllValues().get(0);
        assertEquals("CS101 (Mẫu V2)", savedNew.getName());
        assertEquals("Draft", savedNew.getStatus());
        assertEquals(1, savedNew.getRevision());
    }

    @Test
    void cloneOutlinesToNewTemplate_whenStrategyThrowsException_shouldPropagateForRollback() {
        buildSingleSubScenario("text");
        CustomSubSectionStrategy failingStrategy = mock(CustomSubSectionStrategy.class);
        when(customSubRegistry.get("text")).thenReturn(failingStrategy);
        doThrow(new RuntimeException("DB write failure")).when(failingStrategy).initNewData(any(), any());

        RuntimeException ex = assertThrows(RuntimeException.class,
                () -> cloneService.cloneOutlinesToNewTemplate(2L));

        assertEquals("DB write failure", ex.getMessage());
    }

    @Test
    void cloneOutlinesToNewTemplate_whenTotalSubSectionCountMismatches_shouldThrowRuntimeException() {
        buildSingleSubScenario("text");
        when(subSectionRepo.countBySyllabus(any())).thenReturn(0L);

        RuntimeException ex = assertThrows(RuntimeException.class,
                () -> cloneService.cloneOutlinesToNewTemplate(2L));

        assertTrue(ex.getMessage().contains("Tổng số tiểu mục không khớp"));
    }

    @Test
    void cloneOutlinesToNewTemplate_whenTextSubSectionCountMismatches_shouldThrowRuntimeException() {
        buildSingleSubScenario("text");
        when(subSectionRepo.countBySyllabus(any())).thenReturn(1L);
        when(textSubSectionRepo.countBySyllabus(any())).thenReturn(0L);

        RuntimeException ex = assertThrows(RuntimeException.class,
                () -> cloneService.cloneOutlinesToNewTemplate(2L));

        assertTrue(ex.getMessage().contains("Thiếu dữ liệu tiểu mục văn bản"));
    }

    @Test
    void cloneOutlinesToNewTemplate_whenSelectionSubSectionCountMismatches_shouldThrowRuntimeException() {
        buildSingleSubScenario("selection");
        when(subSectionRepo.countBySyllabus(any())).thenReturn(1L);
        when(textSubSectionRepo.countBySyllabus(any())).thenReturn(0L);
        when(selectionSubSectionRepo.countBySyllabus(any())).thenReturn(0L);

        RuntimeException ex = assertThrows(RuntimeException.class,
                () -> cloneService.cloneOutlinesToNewTemplate(2L));

        assertTrue(ex.getMessage().contains("Thiếu dữ liệu tiểu mục lựa chọn"));
    }

    @Test
    void cloneOutlinesToNewTemplate_whenTableSubSectionCountMismatches_shouldThrowRuntimeException() {
        buildSingleSubScenario("table");
        when(subSectionRepo.countBySyllabus(any())).thenReturn(1L);
        when(textSubSectionRepo.countBySyllabus(any())).thenReturn(0L);
        when(selectionSubSectionRepo.countBySyllabus(any())).thenReturn(0L);
        when(tableSubSectionRepo.countBySyllabus(any())).thenReturn(0L);

        RuntimeException ex = assertThrows(RuntimeException.class,
                () -> cloneService.cloneOutlinesToNewTemplate(2L));

        assertTrue(ex.getMessage().contains("Thiếu dữ liệu tiểu mục bảng"));
    }

    @Test
    void cloneOutlinesToNewTemplate_whenReferenceSubSectionCountMismatches_shouldThrowRuntimeException() {
        buildSingleSubScenario("reference");
        when(subSectionRepo.countBySyllabus(any())).thenReturn(1L);
        when(textSubSectionRepo.countBySyllabus(any())).thenReturn(0L);
        when(selectionSubSectionRepo.countBySyllabus(any())).thenReturn(0L);
        when(tableSubSectionRepo.countBySyllabus(any())).thenReturn(0L);
        when(referenceSubSectionRepo.countBySyllabus(any())).thenReturn(0L);

        RuntimeException ex = assertThrows(RuntimeException.class,
                () -> cloneService.cloneOutlinesToNewTemplate(2L));

        assertTrue(ex.getMessage().contains("Thiếu dữ liệu tiểu mục tham chiếu"));
    }

    @Test
    void cloneOutlinesToNewTemplate_whenMultipleSyllabuses_shouldPreloadTemplateSubsOnceAndIsolateContext() {
        SyllabusesTemplatesyllabus oldTpl = buildTemplate(1L, "V1", null);
        SyllabusesTemplatesyllabus newTpl = buildTemplate(2L, "V2", oldTpl);
        when(templateRepo.findById(2L)).thenReturn(Optional.of(newTpl));
        when(templateRepo.findById(1L)).thenReturn(Optional.of(oldTpl));

        SyllabusesTemplatemainsection tplSec = new SyllabusesTemplatemainsection(10L);
        tplSec.setCode("SEC_1");
        when(templateMainRepo.findByTemplateIdOrderByPositionAsc(newTpl)).thenReturn(List.of(tplSec));

        SyllabusesTemplatesubsection tplRef = new SyllabusesTemplatesubsection(42L);
        tplRef.setCode("objective_outcomes");
        tplRef.setType("reference");
        when(templateSubRepo.findByMainSectionId(tplSec)).thenReturn(List.of(tplRef));

        SyllabusesSyllabus oldSyl1 = new SyllabusesSyllabus(101L);
        oldSyl1.setName("CS101");
        SyllabusesSyllabus oldSyl2 = new SyllabusesSyllabus(102L);
        oldSyl2.setName("CS102");
        when(syllabusRepo.findByTemplateId(oldTpl)).thenReturn(List.of(oldSyl1, oldSyl2));

        SyllabusesMainsection oldSec1 = new SyllabusesMainsection(21L);
        oldSec1.setCode("SEC_1");
        SyllabusesMainsection oldSec2 = new SyllabusesMainsection(22L);
        oldSec2.setCode("SEC_1");
        when(mainSectionRepo.findBySyllabusId(oldSyl1)).thenReturn(List.of(oldSec1));
        when(mainSectionRepo.findBySyllabusId(oldSyl2)).thenReturn(List.of(oldSec2));

        SyllabusesSubsection oldRef1 = new SyllabusesSubsection(31L);
        oldRef1.setCode("objective_outcomes");
        oldRef1.setType("reference");
        SyllabusesSubsection oldRef2 = new SyllabusesSubsection(32L);
        oldRef2.setCode("objective_outcomes");
        oldRef2.setType("reference");
        when(subSectionRepo.findByMainSectionId(oldSec1)).thenReturn(List.of(oldRef1));
        when(subSectionRepo.findByMainSectionId(oldSec2)).thenReturn(List.of(oldRef2));

        ReferencePlugin coPlugin = mock(ReferencePlugin.class);
        when(pluginRegistry.get("objective_outcomes")).thenReturn(coPlugin);
        stubSavePassThrough();
        when(subSectionRepo.countBySyllabus(any())).thenReturn(1L);
        when(textSubSectionRepo.countBySyllabus(any())).thenReturn(0L);
        when(selectionSubSectionRepo.countBySyllabus(any())).thenReturn(0L);
        when(tableSubSectionRepo.countBySyllabus(any())).thenReturn(0L);
        when(referenceSubSectionRepo.countBySyllabus(any())).thenReturn(1L);

        cloneService.cloneOutlinesToNewTemplate(2L);

        verify(templateSubRepo, times(1)).findByMainSectionId(tplSec);
        ArgumentCaptor<SyllabusCloneContext> ctxCaptor = ArgumentCaptor.forClass(SyllabusCloneContext.class);
        verify(coPlugin, times(2)).processSpecificData(any(), any(), ctxCaptor.capture());
        assertTrue(ctxCaptor.getAllValues().get(0) != ctxCaptor.getAllValues().get(1));
    }
}
