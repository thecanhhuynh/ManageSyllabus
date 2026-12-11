package com.htc.service;

import com.htc.pojo.SyllabusesMainsection;
import com.htc.pojo.SyllabusesSubsection;
import com.htc.pojo.SyllabusesSyllabus;
import com.htc.pojo.SyllabusesTemplatemainsection;
import com.htc.pojo.SyllabusesTemplatesubsection;
import com.htc.pojo.SyllabusesTemplatesyllabus;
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
import com.htc.plugin.ReferencePluginRegistry;
import java.util.List;
import java.util.Optional;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class TemplateCloneValidationTest {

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

    private void stubSingleSubSectionFlow(String subType, String oldSubCode, String newSubCode) {
        SyllabusesTemplatesyllabus parent = new SyllabusesTemplatesyllabus(1L);
        parent.setName("Parent");
        SyllabusesTemplatesyllabus current = new SyllabusesTemplatesyllabus(2L);
        current.setName("Child");
        current.setVersion("2.0");
        current.setParentId(parent);

        SyllabusesSyllabus oldSyl = new SyllabusesSyllabus(10L);
        oldSyl.setName("DC Cu");

        SyllabusesTemplatemainsection tplMain = new SyllabusesTemplatemainsection(20L);
        tplMain.setCode("MAIN_1");
        tplMain.setName("Muc 1");
        tplMain.setPosition(1);

        SyllabusesTemplatesubsection tplSub = new SyllabusesTemplatesubsection(30L);
        tplSub.setCode(newSubCode);
        tplSub.setName("Tieu muc 1");
        tplSub.setType(subType);
        tplSub.setPosition(1);

        SyllabusesMainsection oldMain = new SyllabusesMainsection(40L);
        oldMain.setCode("MAIN_1");

        SyllabusesSubsection oldSub = new SyllabusesSubsection(50L);
        oldSub.setCode(oldSubCode);
        oldSub.setType(subType);

        when(templateRepo.findById(2L)).thenReturn(Optional.of(current));
        when(templateRepo.findById(1L)).thenReturn(Optional.of(parent));
        when(templateMainRepo.findByTemplateIdOrderByPositionAsc(current)).thenReturn(List.of(tplMain));
        when(syllabusRepo.findByTemplateId(parent)).thenReturn(List.of(oldSyl));
        when(mainSectionRepo.findBySyllabusId(oldSyl)).thenReturn(List.of(oldMain));
        when(subSectionRepo.findByMainSectionId(oldMain)).thenReturn(List.of(oldSub));
        when(templateSubRepo.findByMainSectionId(tplMain)).thenReturn(List.of(tplSub));

        when(syllabusRepo.save(any(SyllabusesSyllabus.class))).thenAnswer(inv -> {
            SyllabusesSyllabus s = inv.getArgument(0);
            if (s.getId() == null) {
                s.setId(100L);
            }
            return s;
        });
        when(mainSectionRepo.save(any(SyllabusesMainsection.class))).thenAnswer(inv -> {
            SyllabusesMainsection m = inv.getArgument(0);
            m.setId(200L);
            return m;
        });
        when(subSectionRepo.save(any(SyllabusesSubsection.class))).thenAnswer(inv -> {
            SyllabusesSubsection s = inv.getArgument(0);
            s.setId(300L);
            return s;
        });
    }

    @Test
    void cloneOutlinesToNewTemplate_whenTotalSubSectionCountMismatch_shouldThrowRuntimeException() {
        stubSingleSubSectionFlow("text", "SUB_1", "SUB_1");
        when(subSectionRepo.countBySyllabus(any())).thenReturn(0L);

        RuntimeException ex = assertThrows(
                RuntimeException.class,
                () -> cloneService.cloneOutlinesToNewTemplate(2L)
        );
        assertTrue(ex.getMessage().contains("Tổng số SubSection không khớp"));
    }

    @Test
    void cloneOutlinesToNewTemplate_whenTextSubSectionCountMismatch_shouldThrowRuntimeException() {
        stubSingleSubSectionFlow("text", "SUB_1", "SUB_1");
        when(subSectionRepo.countBySyllabus(any())).thenReturn(1L);
        when(textSubSectionRepo.countBySyllabus(any())).thenReturn(0L);

        RuntimeException ex = assertThrows(
                RuntimeException.class,
                () -> cloneService.cloneOutlinesToNewTemplate(2L)
        );
        assertTrue(ex.getMessage().contains("Thiếu bản ghi TextSubSection"));
    }

    @Test
    void cloneOutlinesToNewTemplate_whenSelectionSubSectionCountMismatch_shouldThrowRuntimeException() {
        stubSingleSubSectionFlow("selection", "SUB_1", "SUB_1");
        when(subSectionRepo.countBySyllabus(any())).thenReturn(1L);
        when(textSubSectionRepo.countBySyllabus(any())).thenReturn(0L);
        when(selectionSubSectionRepo.countBySyllabus(any())).thenReturn(0L);

        RuntimeException ex = assertThrows(
                RuntimeException.class,
                () -> cloneService.cloneOutlinesToNewTemplate(2L)
        );
        assertTrue(ex.getMessage().contains("Thiếu bản ghi SelectionSubSection"));
    }

    @Test
    void cloneOutlinesToNewTemplate_whenTableSubSectionCountMismatch_shouldThrowRuntimeException() {
        stubSingleSubSectionFlow("table", "SUB_1", "SUB_1");
        when(subSectionRepo.countBySyllabus(any())).thenReturn(1L);
        when(textSubSectionRepo.countBySyllabus(any())).thenReturn(0L);
        when(selectionSubSectionRepo.countBySyllabus(any())).thenReturn(0L);
        when(tableSubSectionRepo.countBySyllabus(any())).thenReturn(0L);

        RuntimeException ex = assertThrows(
                RuntimeException.class,
                () -> cloneService.cloneOutlinesToNewTemplate(2L)
        );
        assertTrue(ex.getMessage().contains("Thiếu bản ghi TableSubSection"));
    }

    @Test
    void cloneOutlinesToNewTemplate_whenReferenceSubSectionCountMismatch_shouldThrowRuntimeException() {
        stubSingleSubSectionFlow("reference", "credit", "credit");
        when(subSectionRepo.countBySyllabus(any())).thenReturn(1L);
        when(textSubSectionRepo.countBySyllabus(any())).thenReturn(0L);
        when(selectionSubSectionRepo.countBySyllabus(any())).thenReturn(0L);
        when(tableSubSectionRepo.countBySyllabus(any())).thenReturn(0L);
        when(referenceSubSectionRepo.countBySyllabus(any())).thenReturn(0L);

        RuntimeException ex = assertThrows(
                RuntimeException.class,
                () -> cloneService.cloneOutlinesToNewTemplate(2L)
        );
        assertTrue(ex.getMessage().contains("Thiếu bản ghi ReferenceSubSection"));
    }

    @Test
    void cloneOutlinesToNewTemplate_whenOldSubCodeHasWhitespace_shouldTrimAndCloneExistingData() {
        stubSingleSubSectionFlow("text", "  SUB_TRIM  ", "SUB_TRIM");
        CustomSubSectionStrategy textStrategy = mock(CustomSubSectionStrategy.class);
        when(customSubRegistry.get("text")).thenReturn(textStrategy);
        when(subSectionRepo.countBySyllabus(any())).thenReturn(1L);
        when(textSubSectionRepo.countBySyllabus(any())).thenReturn(1L);
        when(selectionSubSectionRepo.countBySyllabus(any())).thenReturn(0L);
        when(tableSubSectionRepo.countBySyllabus(any())).thenReturn(0L);
        when(referenceSubSectionRepo.countBySyllabus(any())).thenReturn(0L);

        cloneService.cloneOutlinesToNewTemplate(2L);

        verify(textStrategy).cloneData(eq(50L), eq(30L), any(SyllabusesSubsection.class));
        verify(textStrategy, never()).initNewData(any(), any());
    }
}
