/*
 * Click nbfs://nbhost/SystemFileSystem/Templates/Licenses/license-default.txt to change this license
 * Click nbfs://nbhost/SystemFileSystem/Templates/Classes/Class.java to edit this template
 */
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
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import java.util.Collections;
import java.util.Date;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/**
 * Service ban hành đề cương mẫu và nhân bản toàn bộ đề cương từ mẫu cũ sang mẫu mới.
 */
@Service
public class TemplateCloneService {

    private static final Logger LOG = LoggerFactory.getLogger(TemplateCloneService.class);
    private static final int BATCH_FLUSH_SIZE = 20;
    private static final Set<String> CUSTOM_SUB_TYPES = Set.of("text", "selection", "table");

    @Autowired
    private TemplateMainSectionRepository templateMainRepo;
    @Autowired
    private SyllabusRepository syllabusRepo;
    @Autowired
    private TemplateSyllabusRepository templateRepo;
    @Autowired
    private TemplateSubSectionRepository templateSubRepo;
    @Autowired
    private SubSectionRepository subSectionRepo;
    @Autowired
    private MainSectionRepository mainSectionRepo;
    @Autowired
    private CustomSubRegistry customSubRegistry;
    @Autowired
    private ReferencePluginRegistry pluginRegistry;
    @Autowired
    private TextSubSectionRepository textSubSectionRepo;
    @Autowired
    private SelectionSubSectionRepository selectionSubSectionRepo;
    @Autowired
    private TableSubSectionRepository tableSubSectionRepo;
    @Autowired
    private ReferenceSubSectionRepository referenceSubSectionRepo;
    @PersistenceContext
    private EntityManager entityManager;
    @Autowired(required = false)
    private MeterRegistry meterRegistry;

    /**
     * Kích hoạt đề cương mẫu mới và nhân bản toàn bộ đề cương từ mẫu gốc sang mẫu mới.
     *
     * @param templateId ID của đề cương mẫu cần ban hành
     */
    @Transactional
    public void cloneOutlinesToNewTemplate(long templateId) {
        Timer.Sample timerSample = meterRegistry != null ? Timer.start(meterRegistry) : null;
        int clonedCount = 0;
        try {
            SyllabusesTemplatesyllabus currentTemplate = activateTemplate(templateId);
            if (currentTemplate.getParentId() == null) {
                return;
            }
            clonedCount = cloneAllSyllabusesFromParent(currentTemplate);
        } finally {
            recordMetrics(timerSample, clonedCount);
        }
    }

    private SyllabusesTemplatesyllabus activateTemplate(long templateId) {
        SyllabusesTemplatesyllabus currentTemplate = this.templateRepo.findById(templateId)
                .orElseThrow(() -> new RuntimeException("Không tìm thấy đề cương mẫu hiện tại."));
        currentTemplate.setIsActive(true);
        this.templateRepo.save(currentTemplate);
        return currentTemplate;
    }

    private int cloneAllSyllabusesFromParent(SyllabusesTemplatesyllabus currentTemplate) {
        SyllabusesTemplatesyllabus oldTemplate = this.templateRepo.findById(currentTemplate.getParentId().getId())
                .orElseThrow(() -> new RuntimeException("Không tìm thấy đề cương mẫu gốc trước đó."));

        List<SyllabusesTemplatemainsection> newTemplateSections =
                this.templateMainRepo.findByTemplateIdOrderByPositionAsc(currentTemplate);
        Map<Long, List<SyllabusesTemplatesubsection>> templateSubsMap =
                preloadTemplateSubSections(newTemplateSections);
        List<SyllabusesSyllabus> syllabuses = this.syllabusRepo.findByTemplateId(oldTemplate);

        String templateName = currentTemplate.getName();
        String templateVersion = currentTemplate.getVersion();
        Long currentTemplateId = currentTemplate.getId();
        SyllabusesTemplatesyllabus templateRef = currentTemplate;

        int processed = 0;
        for (SyllabusesSyllabus syllabusItem : syllabuses) {
            SyllabusesSyllabus oldSyllabus = ensureManagedSyllabus(syllabusItem);
            cloneSingleSyllabus(oldSyllabus, templateRef, templateName, templateVersion,
                    newTemplateSections, templateSubsMap);
            processed++;
            if (shouldFlushBatch(processed)) {
                flushAndClearPersistenceContext();
                templateRef = getTemplateReference(currentTemplateId, currentTemplate);
            }
        }
        return processed;
    }

    private Map<Long, List<SyllabusesTemplatesubsection>> preloadTemplateSubSections(
            List<SyllabusesTemplatemainsection> newTemplateSections) {
        Map<Long, List<SyllabusesTemplatesubsection>> result = new HashMap<>();
        for (SyllabusesTemplatemainsection tplSec : newTemplateSections) {
            List<SyllabusesTemplatesubsection> subs = this.templateSubRepo.findByMainSectionId(tplSec);
            result.put(tplSec.getId(), subs != null ? subs : Collections.emptyList());
        }
        return result;
    }

    private void cloneSingleSyllabus(
            SyllabusesSyllabus oldSyllabus,
            SyllabusesTemplatesyllabus templateRef,
            String templateName,
            String templateVersion,
            List<SyllabusesTemplatemainsection> newTemplateSections,
            Map<Long, List<SyllabusesTemplatesubsection>> templateSubsMap) {
        SyllabusCloneContext context = new SyllabusCloneContext();
        SyllabusesSyllabus newSyllabus = createClonedSyllabus(
                oldSyllabus, templateRef, templateName, templateVersion);
        copyTrainingProgramLinks(oldSyllabus, newSyllabus);

        Map<String, SyllabusesMainsection> oldSecMap = indexOldMainSections(oldSyllabus);
        Map<String, Integer> expectedTypeCounts = initExpectedCounts();
        int totalExpectedSubSections = 0;

        for (SyllabusesTemplatemainsection newTplSec : newTemplateSections) {
            List<SyllabusesTemplatesubsection> newTplSubs =
                    templateSubsMap.getOrDefault(newTplSec.getId(), Collections.emptyList());
            totalExpectedSubSections += cloneMainSection(
                    oldSyllabus, newSyllabus, newTplSec, newTplSubs,
                    oldSecMap, context, expectedTypeCounts);
        }
        validateInsertedSubSections(newSyllabus, totalExpectedSubSections, expectedTypeCounts);
    }

    private SyllabusesSyllabus createClonedSyllabus(
            SyllabusesSyllabus oldSyllabus,
            SyllabusesTemplatesyllabus templateRef,
            String templateName,
            String templateVersion) {
        Date now = new Date();
        SyllabusesSyllabus newSyllabus = new SyllabusesSyllabus();
        newSyllabus.setName(oldSyllabus.getName() + " (Mẫu " + templateName + ")");
        newSyllabus.setCreatedDate(now);
        newSyllabus.setStartDateEdition(now);
        newSyllabus.setEndDateEdition(now);
        newSyllabus.setEditDate("Ban hành mẫu mới");
        newSyllabus.setStatus("Draft");
        newSyllabus.setTemplateId(templateRef);
        newSyllabus.setSubjectId(oldSyllabus.getSubjectId());
        newSyllabus.setLecturerId(oldSyllabus.getLecturerId());
        newSyllabus.setFacultyId(oldSyllabus.getFacultyId());
        newSyllabus.setVersion(templateVersion);
        newSyllabus.setRevision(oldSyllabus.getRevision() != null ? oldSyllabus.getRevision() : 1);
        return this.syllabusRepo.save(newSyllabus);
    }

    private void copyTrainingProgramLinks(
            SyllabusesSyllabus oldSyllabus, SyllabusesSyllabus newSyllabus) {
        Set<SyllabusesTrainingprogramsyllabus> oldLinks =
                oldSyllabus.getSyllabusesTrainingprogramsyllabusSet();
        if (oldLinks == null) {
            return;
        }
        Set<SyllabusesTrainingprogramsyllabus> newLinks = new HashSet<>();
        for (SyllabusesTrainingprogramsyllabus oldLink : oldLinks) {
            SyllabusesTrainingprogramsyllabus newLink = new SyllabusesTrainingprogramsyllabus();
            newLink.setTrainingProgramId(oldLink.getTrainingProgramId());
            newLink.setSyllabusId(newSyllabus);
            newLinks.add(newLink);
        }
        newSyllabus.setSyllabusesTrainingprogramsyllabusSet(newLinks);
        this.syllabusRepo.save(newSyllabus);
    }

    private Map<String, SyllabusesMainsection> indexOldMainSections(SyllabusesSyllabus oldSyllabus) {
        List<SyllabusesMainsection> oldSections = this.mainSectionRepo.findBySyllabusId(oldSyllabus);
        Map<String, SyllabusesMainsection> oldSecMap = new HashMap<>();
        for (SyllabusesMainsection oldSec : oldSections) {
            oldSecMap.put(oldSec.getCode(), oldSec);
        }
        LOG.debug("Loaded {} old main sections for syllabus {}", oldSecMap.size(), oldSyllabus.getId());
        return oldSecMap;
    }

    private int cloneMainSection(
            SyllabusesSyllabus oldSyllabus,
            SyllabusesSyllabus newSyllabus,
            SyllabusesTemplatemainsection newTplSec,
            List<SyllabusesTemplatesubsection> newTplSubs,
            Map<String, SyllabusesMainsection> oldSecMap,
            SyllabusCloneContext context,
            Map<String, Integer> expectedTypeCounts) {
        SyllabusesMainsection newSec = createMainSection(newTplSec, newSyllabus);
        Map<String, SyllabusesSubsection> oldSubMap = loadOldSubSections(newTplSec, oldSecMap);

        int count = 0;
        for (SyllabusesTemplatesubsection newTplSub : newTplSubs) {
            String type = newTplSub.getType().toLowerCase();
            expectedTypeCounts.put(type, expectedTypeCounts.getOrDefault(type, 0) + 1);
            count++;

            SyllabusesSubsection newSub = createSubSection(newTplSub, newSec);
            cloneOrInitSubSectionData(oldSyllabus, newSyllabus, newTplSub, newSub, oldSubMap, context);
        }
        return count;
    }

    private SyllabusesMainsection createMainSection(
            SyllabusesTemplatemainsection newTplSec, SyllabusesSyllabus newSyllabus) {
        SyllabusesMainsection newSec = new SyllabusesMainsection();
        newSec.setName(newTplSec.getName());
        newSec.setCreatedDate(new Date());
        newSec.setCode(newTplSec.getCode());
        newSec.setPosition(newTplSec.getPosition());
        newSec.setSyllabusId(newSyllabus);
        return this.mainSectionRepo.save(newSec);
    }

    private Map<String, SyllabusesSubsection> loadOldSubSections(
            SyllabusesTemplatemainsection newTplSec, Map<String, SyllabusesMainsection> oldSecMap) {
        String targetSecCode = newTplSec.getCode() != null ? newTplSec.getCode().trim() : "";
        SyllabusesMainsection oldMainSec = oldSecMap.get(targetSecCode);
        if (oldMainSec == null) {
            return Collections.emptyMap();
        }
        List<SyllabusesSubsection> oldSubs = this.subSectionRepo.findByMainSectionId(oldMainSec);
        Map<String, SyllabusesSubsection> oldSubMap = new HashMap<>();
        for (SyllabusesSubsection oldSub : oldSubs) {
            if (oldSub.getCode() != null) {
                oldSubMap.put(oldSub.getCode().trim(), oldSub);
            }
        }
        return oldSubMap;
    }

    private SyllabusesSubsection createSubSection(
            SyllabusesTemplatesubsection newTplSub, SyllabusesMainsection newSec) {
        SyllabusesSubsection newSub = new SyllabusesSubsection();
        newSub.setName(newTplSub.getName());
        newSub.setCode(newTplSub.getCode());
        newSub.setType(newTplSub.getType());
        newSub.setPosition(newTplSub.getPosition());
        newSub.setMainSectionId(newSec);
        newSub.setCreatedDate(new Date());
        newSub.setRequiresUpdate(Boolean.FALSE);
        return this.subSectionRepo.save(newSub);
    }

    private void cloneOrInitSubSectionData(
            SyllabusesSyllabus oldSyllabus,
            SyllabusesSyllabus newSyllabus,
            SyllabusesTemplatesubsection newTplSub,
            SyllabusesSubsection newSub,
            Map<String, SyllabusesSubsection> oldSubMap,
            SyllabusCloneContext context) {
        SyllabusesSubsection oldSub = oldSubMap.get(newTplSub.getCode());
        if (oldSub == null) {
            CustomSubSectionStrategy strategy = customSubRegistry.get(newTplSub.getType());
            if (strategy != null) {
                strategy.initNewData(newTplSub.getId(), newSub);
            }
            return;
        }
        if (CUSTOM_SUB_TYPES.contains(newTplSub.getType())) {
            CustomSubSectionStrategy strategy = customSubRegistry.get(oldSub.getType());
            if (strategy != null) {
                strategy.cloneData(oldSub.getId(), newTplSub.getId(), newSub);
            }
            return;
        }
        ReferencePlugin plugin = pluginRegistry.get(oldSub.getCode());
        if (plugin != null) {
            plugin.processSpecificData(oldSyllabus, newSyllabus, context);
        }
        CustomSubSectionStrategy refStrategy = customSubRegistry.get("reference");
        if (refStrategy != null) {
            refStrategy.cloneData(oldSub.getId(), newSub);
        }
    }

    private Map<String, Integer> initExpectedCounts() {
        Map<String, Integer> expectedTypeCounts = new HashMap<>();
        expectedTypeCounts.put("text", 0);
        expectedTypeCounts.put("selection", 0);
        expectedTypeCounts.put("table", 0);
        expectedTypeCounts.put("reference", 0);
        return expectedTypeCounts;
    }

    private SyllabusesSyllabus ensureManagedSyllabus(SyllabusesSyllabus syllabus) {
        if (entityManager == null || syllabus.getId() == null) {
            return syllabus;
        }
        if (entityManager.contains(syllabus)) {
            return syllabus;
        }
        return this.syllabusRepo.findById(syllabus.getId()).orElse(syllabus);
    }

    private boolean shouldFlushBatch(int processed) {
        return entityManager != null && processed % BATCH_FLUSH_SIZE == 0;
    }

    private void flushAndClearPersistenceContext() {
        entityManager.flush();
        entityManager.clear();
    }

    private SyllabusesTemplatesyllabus getTemplateReference(
            Long templateId, SyllabusesTemplatesyllabus fallback) {
        if (entityManager == null || templateId == null) {
            return fallback;
        }
        return entityManager.getReference(SyllabusesTemplatesyllabus.class, templateId);
    }

    private void recordMetrics(Timer.Sample timerSample, int clonedCount) {
        if (meterRegistry == null) {
            return;
        }
        if (timerSample != null) {
            timerSample.stop(meterRegistry.timer("publish.template.clone.duration"));
        }
        if (clonedCount > 0) {
            meterRegistry.counter("publish.template.syllabuses.cloned").increment(clonedCount);
        }
    }

    private void validateInsertedSubSections(
            SyllabusesSyllabus newSyllabus,
            int totalExpected,
            Map<String, Integer> expectedCounts) {
        long actualTotal = this.subSectionRepo.countBySyllabus(newSyllabus);
        if (actualTotal != totalExpected) {
            throw new RuntimeException(String.format(
                    "Lỗi nhân bản đề cương: Tổng số tiểu mục không khớp! Kỳ vọng: %d, Thực tế: %d",
                    totalExpected, actualTotal));
        }

        assertSubSectionTypeCount("văn bản", expectedCounts.getOrDefault("text", 0),
                this.textSubSectionRepo.countBySyllabus(newSyllabus));
        assertSubSectionTypeCount("lựa chọn", expectedCounts.getOrDefault("selection", 0),
                this.selectionSubSectionRepo.countBySyllabus(newSyllabus));
        assertSubSectionTypeCount("bảng", expectedCounts.getOrDefault("table", 0),
                this.tableSubSectionRepo.countBySyllabus(newSyllabus));
        assertSubSectionTypeCount("tham chiếu", expectedCounts.getOrDefault("reference", 0),
                this.referenceSubSectionRepo.countBySyllabus(newSyllabus));
    }

    private void assertSubSectionTypeCount(String label, int expected, long actual) {
        if (actual != expected) {
            throw new RuntimeException(String.format(
                    "Lỗi nhân bản đề cương: Thiếu dữ liệu tiểu mục %s! Kỳ vọng: %d, Thực tế: %d",
                    label, expected, actual));
        }
    }
}
