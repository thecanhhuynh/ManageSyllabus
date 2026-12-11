package com.htc.strategy;

import com.htc.pojo.SyllabusesAttributegroup;
import com.htc.pojo.SyllabusesAttributevalue;
import com.htc.pojo.SyllabusesReferencesubsection;
import com.htc.pojo.SyllabusesSelectionsubsection;
import com.htc.pojo.SyllabusesSubsection;
import com.htc.pojo.SyllabusesSubsectionattributevalue;
import com.htc.pojo.SyllabusesTablesubsection;
import com.htc.pojo.SyllabusesTemplateselectionsubsection;
import com.htc.pojo.SyllabusesTemplatetablesubsection;
import com.htc.pojo.SyllabusesTemplatetextsubsection;
import com.htc.pojo.SyllabusesTextsubsection;
import com.htc.repository.AttributeGroupRepository;
import com.htc.repository.ReferenceSubSectionRepository;
import com.htc.repository.SelectionSubSectionRepository;
import com.htc.repository.SubSectionAttributeValueRepository;
import com.htc.repository.TableSubSectionRepository;
import com.htc.repository.TemplateSelectionRepository;
import com.htc.repository.TemplateTableRepository;
import com.htc.repository.TemplateTextRepository;
import com.htc.repository.TextSubSectionRepository;
import java.util.Collections;
import java.util.List;
import java.util.Optional;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertSame;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class SubSectionStrategiesTest {

    @Mock private TextSubSectionRepository textSubSectionRepo;
    @Mock private TemplateTextRepository templateTextRepo;
    @InjectMocks private TextSubSectionStrategy textStrategy;

    @Mock private TableSubSectionRepository tableSubSectionRepo;
    @Mock private TemplateTableRepository templateTableRepo;
    @InjectMocks private TableSubSectionStrategy tableStrategy;

    @Mock private SelectionSubSectionRepository selectionSubSectionRepo;
    @Mock private SubSectionAttributeValueRepository subSectionAttributeValueRepo;
    @Mock private TemplateSelectionRepository templateSelectionRepo;
    @Mock private AttributeGroupRepository attributeGroupRepo;
    @InjectMocks private SelectionSubSectionStrategy selectionStrategy;

    @Mock private ReferenceSubSectionRepository refRepo;
    @InjectMocks private ReferenceSubSectionStrategy referenceStrategy;

    @Test
    void get_whenTypeIsRegistered_shouldReturnMatchingStrategy() {
        CustomSubRegistry registry = new CustomSubRegistry(
                List.of(textStrategy, tableStrategy, selectionStrategy, referenceStrategy));

        assertSame(textStrategy, registry.get("text"));
        assertSame(tableStrategy, registry.get("table"));
        assertSame(selectionStrategy, registry.get("selection"));
        assertSame(referenceStrategy, registry.get("reference"));
    }

    @Test
    void get_whenTypeIsUnknown_shouldReturnNull() {
        CustomSubRegistry registry = new CustomSubRegistry(List.of(textStrategy));
        assertNull(registry.get("unknown"));
    }

    @Test
    void get_whenTypeIsNullOrEmpty_shouldReturnNullSafely() {
        CustomSubRegistry registry = new CustomSubRegistry(List.of(textStrategy));
        assertNull(registry.get(null));
        assertNull(registry.get(""));
    }

    @Test
    void getType_whenTextStrategy_shouldReturnText() {
        assertEquals("text", textStrategy.getType());
    }

    @Test
    void cloneData_whenNewTemplateTextExists_shouldPreferNewDisplayModeAndPlaceholder() {
        SyllabusesTextsubsection oldText = new SyllabusesTextsubsection(1L);
        oldText.setContent("Old content");
        oldText.setDisplayMode("input");
        oldText.setPlaceHolder("Old placeholder");
        when(textSubSectionRepo.findById(1L)).thenReturn(Optional.of(oldText));

        SyllabusesTemplatetextsubsection newTplText = new SyllabusesTemplatetextsubsection(2L);
        newTplText.setDisplayMode("readonly");
        newTplText.setPlaceHolder("New placeholder");
        when(templateTextRepo.findById(2L)).thenReturn(Optional.of(newTplText));

        textStrategy.cloneData(1L, 2L, new SyllabusesSubsection(99L));

        ArgumentCaptor<SyllabusesTextsubsection> captor = ArgumentCaptor.forClass(SyllabusesTextsubsection.class);
        verify(textSubSectionRepo).save(captor.capture());
        assertEquals(99L, captor.getValue().getSubsectionPtrId());
        assertEquals("Old content", captor.getValue().getContent());
        assertEquals("readonly", captor.getValue().getDisplayMode());
        assertEquals("New placeholder", captor.getValue().getPlaceHolder());
    }

    @Test
    void cloneData_whenSubjectLinkedCode_shouldPopulateFromSubjectAndSetReadonly() {
        SyllabusesTextsubsection oldText = new SyllabusesTextsubsection(11L);
        oldText.setContent("Old manual text");
        oldText.setDisplayMode("textarea");
        when(textSubSectionRepo.findById(11L)).thenReturn(Optional.of(oldText));

        com.htc.pojo.SyllabusesSubject subject = new com.htc.pojo.SyllabusesSubject(1L);
        subject.setName("Kien truc phan mem");
        subject.setCode("SE301");
        com.htc.pojo.SyllabusesSyllabus syllabus = new com.htc.pojo.SyllabusesSyllabus(2L);
        syllabus.setSubjectId(subject);
        com.htc.pojo.SyllabusesMainsection mainSec = new com.htc.pojo.SyllabusesMainsection(3L);
        mainSec.setSyllabusId(syllabus);
        SyllabusesSubsection newSub = new SyllabusesSubsection(77L);
        newSub.setCode("subject_name_vi");
        newSub.setMainSectionId(mainSec);

        textStrategy.cloneData(11L, null, newSub);

        ArgumentCaptor<SyllabusesTextsubsection> captor = ArgumentCaptor.forClass(SyllabusesTextsubsection.class);
        verify(textSubSectionRepo).save(captor.capture());
        assertEquals("Kien truc phan mem", captor.getValue().getContent());
        assertEquals("readonly", captor.getValue().getDisplayMode());
    }

    @Test
    void cloneData_whenTwoArgsCalled_shouldFallbackToOldDisplayModeAndPlaceholder() {
        SyllabusesTextsubsection oldText = new SyllabusesTextsubsection(1L);
        oldText.setContent("ABC");
        oldText.setDisplayMode("textarea");
        oldText.setPlaceHolder("Nhập");
        when(textSubSectionRepo.findById(1L)).thenReturn(Optional.of(oldText));

        textStrategy.cloneData(1L, new SyllabusesSubsection(98L));

        ArgumentCaptor<SyllabusesTextsubsection> captor = ArgumentCaptor.forClass(SyllabusesTextsubsection.class);
        verify(textSubSectionRepo).save(captor.capture());
        assertEquals("ABC", captor.getValue().getContent());
        assertEquals("textarea", captor.getValue().getDisplayMode());
        assertEquals("Nhập", captor.getValue().getPlaceHolder());
    }

    @Test
    void cloneData_whenDisplayModeIsNull_shouldDefaultToTextarea() {
        SyllabusesTextsubsection oldText = new SyllabusesTextsubsection(1L);
        oldText.setContent("Text");
        oldText.setDisplayMode(null);
        oldText.setPlaceHolder(null);
        when(textSubSectionRepo.findById(1L)).thenReturn(Optional.of(oldText));
        when(templateTextRepo.findById(2L)).thenReturn(Optional.empty());

        textStrategy.cloneData(1L, 2L, new SyllabusesSubsection(97L));

        ArgumentCaptor<SyllabusesTextsubsection> captor = ArgumentCaptor.forClass(SyllabusesTextsubsection.class);
        verify(textSubSectionRepo).save(captor.capture());
        assertEquals("textarea", captor.getValue().getDisplayMode());
        assertEquals("", captor.getValue().getPlaceHolder());
    }

    @Test
    void cloneData_whenOldTextIsMissing_shouldThrowRuntimeException() {
        when(textSubSectionRepo.findById(1L)).thenReturn(Optional.empty());
        SyllabusesSubsection newSub = new SyllabusesSubsection(99L);

        assertThrows(RuntimeException.class, () -> textStrategy.cloneData(1L, 2L, newSub));
    }

    @Test
    void initNewData_whenTemplateTextExists_shouldSaveDefaultContent() {
        SyllabusesTemplatetextsubsection tplText = new SyllabusesTemplatetextsubsection(5L);
        tplText.setDisplayMode(null);
        tplText.setPlaceHolder("Nhập mô tả");
        when(templateTextRepo.findById(5L)).thenReturn(Optional.of(tplText));

        textStrategy.initNewData(5L, new SyllabusesSubsection(95L));

        ArgumentCaptor<SyllabusesTextsubsection> captor = ArgumentCaptor.forClass(SyllabusesTextsubsection.class);
        verify(textSubSectionRepo).save(captor.capture());
        assertEquals(95L, captor.getValue().getSubsectionPtrId());
        assertEquals("Nhập mô tả", captor.getValue().getPlaceHolder());
        assertEquals("textarea", captor.getValue().getDisplayMode());
    }

    @Test
    void initNewData_whenTemplateTextMissing_shouldReturnWithoutSaving() {
        when(templateTextRepo.findById(5L)).thenReturn(Optional.empty());
        textStrategy.initNewData(5L, new SyllabusesSubsection(99L));

        verify(textSubSectionRepo, never()).save(any());
    }

    @Test
    void getType_whenTableStrategy_shouldReturnTable() {
        assertEquals("table", tableStrategy.getType());
    }

    @Test
    void cloneData_whenOldTableHasJson_shouldPreserveData() {
        SyllabusesTablesubsection oldTable = new SyllabusesTablesubsection(1L);
        oldTable.setData("{\"columns\":[\"C1\"],\"rows\":[[\"V1\"]]}");
        when(tableSubSectionRepo.findById(1L)).thenReturn(Optional.of(oldTable));

        tableStrategy.cloneData(1L, new SyllabusesSubsection(51L));

        ArgumentCaptor<SyllabusesTablesubsection> captor = ArgumentCaptor.forClass(SyllabusesTablesubsection.class);
        verify(tableSubSectionRepo).save(captor.capture());
        assertEquals("{\"columns\":[\"C1\"],\"rows\":[[\"V1\"]]}", captor.getValue().getData());
    }

    @Test
    void cloneData_whenOldTableJsonIsNull_shouldUseDefaultEmptyJson() {
        SyllabusesTablesubsection oldTable = new SyllabusesTablesubsection(1L);
        oldTable.setData(null);
        when(tableSubSectionRepo.findById(1L)).thenReturn(Optional.of(oldTable));

        tableStrategy.cloneData(1L, new SyllabusesSubsection(50L));

        ArgumentCaptor<SyllabusesTablesubsection> captor = ArgumentCaptor.forClass(SyllabusesTablesubsection.class);
        verify(tableSubSectionRepo).save(captor.capture());
        assertEquals("{\"columns\":[],\"rows\":[]}", captor.getValue().getData());
    }

    @Test
    void initNewData_whenTemplateTableHasSchema_shouldCopySchemaToData() {
        SyllabusesTemplatetablesubsection tplTable = new SyllabusesTemplatetablesubsection(3L);
        tplTable.setTableSchema("{\"columns\":[\"A\"],\"rows\":[]}");
        when(templateTableRepo.findById(3L)).thenReturn(Optional.of(tplTable));

        tableStrategy.initNewData(3L, new SyllabusesSubsection(60L));

        ArgumentCaptor<SyllabusesTablesubsection> captor = ArgumentCaptor.forClass(SyllabusesTablesubsection.class);
        verify(tableSubSectionRepo).save(captor.capture());
        assertEquals(60L, captor.getValue().getSubsectionPtrId());
        assertEquals("{\"columns\":[\"A\"],\"rows\":[]}", captor.getValue().getData());
    }

    @Test
    void initNewData_whenTemplateTableMissing_shouldUseDefaultEmptyJson() {
        when(templateTableRepo.findById(3L)).thenReturn(Optional.empty());

        tableStrategy.initNewData(3L, new SyllabusesSubsection(61L));

        ArgumentCaptor<SyllabusesTablesubsection> captor = ArgumentCaptor.forClass(SyllabusesTablesubsection.class);
        verify(tableSubSectionRepo).save(captor.capture());
        assertEquals("{\"columns\":[],\"rows\":[]}", captor.getValue().getData());
    }

    @Test
    void getType_whenSelectionStrategy_shouldReturnSelection() {
        assertEquals("selection", selectionStrategy.getType());
    }

    @Test
    void cloneData_whenOldSelectionHasRelations_shouldCloneSelectionAndRelations() {
        SyllabusesAttributegroup group = new SyllabusesAttributegroup(7L);
        SyllabusesSelectionsubsection oldSel = new SyllabusesSelectionsubsection(10L);
        oldSel.setAttributeGroupId(group);
        when(selectionSubSectionRepo.findById(10L)).thenReturn(Optional.of(oldSel));
        when(selectionSubSectionRepo.save(any())).thenAnswer(inv -> inv.getArgument(0));

        SyllabusesSubsectionattributevalue firstRelation = new SyllabusesSubsectionattributevalue();
        firstRelation.setAttributeValueId(new SyllabusesAttributevalue(88L));
        SyllabusesSubsectionattributevalue secondRelation = new SyllabusesSubsectionattributevalue();
        secondRelation.setAttributeValueId(new SyllabusesAttributevalue(89L));
        when(subSectionAttributeValueRepo.findBySubsectionId(oldSel)).thenReturn(List.of(firstRelation, secondRelation));

        selectionStrategy.cloneData(10L, new SyllabusesSubsection(70L));

        verify(selectionSubSectionRepo).save(any(SyllabusesSelectionsubsection.class));
        verify(subSectionAttributeValueRepo).saveAll(any());
    }

    @Test
    void cloneData_whenOldSelectionHasNoRelations_shouldSkipSaveAll() {
        SyllabusesSelectionsubsection oldSel = new SyllabusesSelectionsubsection(10L);
        when(selectionSubSectionRepo.findById(10L)).thenReturn(Optional.of(oldSel));
        when(selectionSubSectionRepo.save(any())).thenAnswer(inv -> inv.getArgument(0));
        when(subSectionAttributeValueRepo.findBySubsectionId(oldSel)).thenReturn(Collections.emptyList());

        selectionStrategy.cloneData(10L, new SyllabusesSubsection(72L));

        verify(selectionSubSectionRepo).save(any(SyllabusesSelectionsubsection.class));
        verify(subSectionAttributeValueRepo, never()).saveAll(any());
    }

    @Test
    void cloneData_whenOldSelectionMissing_shouldReturnEarly() {
        when(selectionSubSectionRepo.findById(10L)).thenReturn(Optional.empty());

        selectionStrategy.cloneData(10L, new SyllabusesSubsection(73L));

        verify(selectionSubSectionRepo, never()).save(any());
    }

    @Test
    void initNewData_whenTemplateSelectionHasGroup_shouldAssignAttributeGroup() {
        SyllabusesTemplateselectionsubsection tplSel = new SyllabusesTemplateselectionsubsection(4L);
        tplSel.setAttributeGroupId(7);
        SyllabusesAttributegroup group = new SyllabusesAttributegroup(7L);
        when(templateSelectionRepo.findById(4L)).thenReturn(Optional.of(tplSel));
        when(attributeGroupRepo.findById(7L)).thenReturn(Optional.of(group));

        selectionStrategy.initNewData(4L, new SyllabusesSubsection(71L));

        ArgumentCaptor<SyllabusesSelectionsubsection> captor = ArgumentCaptor.forClass(SyllabusesSelectionsubsection.class);
        verify(selectionSubSectionRepo).save(captor.capture());
        assertSame(group, captor.getValue().getAttributeGroupId());
    }

    @Test
    void getType_whenReferenceStrategy_shouldReturnReference() {
        assertEquals("reference", referenceStrategy.getType());
    }

    @Test
    void cloneData_whenReferenceSubSectionCloned_shouldSavePointer() {
        referenceStrategy.cloneData(1L, new SyllabusesSubsection(80L));

        ArgumentCaptor<SyllabusesReferencesubsection> captor = ArgumentCaptor.forClass(SyllabusesReferencesubsection.class);
        verify(refRepo).save(captor.capture());
        assertEquals(80L, captor.getValue().getSubsectionPtrId());
    }

    @Test
    void initNewData_whenReferenceSubSectionInitialized_shouldSavePointer() {
        referenceStrategy.initNewData(2L, new SyllabusesSubsection(81L));

        ArgumentCaptor<SyllabusesReferencesubsection> captor = ArgumentCaptor.forClass(SyllabusesReferencesubsection.class);
        verify(refRepo).save(captor.capture());
        assertEquals(81L, captor.getValue().getSubsectionPtrId());
    }
}
