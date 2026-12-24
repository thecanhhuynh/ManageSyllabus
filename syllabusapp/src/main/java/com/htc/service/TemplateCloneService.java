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
import java.util.Date;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/**
 *
 * @author Admin
 */
@Service
public class TemplateCloneService {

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

    @Transactional
    public void cloneOutlinesToNewTemplate(long templateId) {
        SyllabusCloneContext context = new SyllabusCloneContext();
        SyllabusesTemplatesyllabus currentTemplate = this.templateRepo.findById(templateId)
                .orElseThrow(() -> new RuntimeException("Không tìm thấy đề cương mẫu hiện tại."));
        currentTemplate.setIsActive(true);
        this.templateRepo.save(currentTemplate);

        if (currentTemplate.getParentId() == null) {
            return;
        }

        SyllabusesTemplatesyllabus oldTemplate = this.templateRepo.findById(currentTemplate.getParentId().getId())
                .orElseThrow(() -> new RuntimeException("Không tìm thấy đề cương mẫu gốc trước đó."));

        List<SyllabusesTemplatemainsection> newTemplateSections = this.templateMainRepo.findByTemplateIdOrderByPositionAsc(currentTemplate);
        List<SyllabusesSyllabus> syllabuses = this.syllabusRepo.findByTemplateId(oldTemplate);

        for (SyllabusesSyllabus oldSyllabus : syllabuses) {
            SyllabusesSyllabus newSyllabus = new SyllabusesSyllabus();
            newSyllabus.setName(oldSyllabus.getName() + " (Mẫu " + currentTemplate.getName()+ ")");
            newSyllabus.setCreatedDate(new Date());
            newSyllabus.setStartDateEdition(new Date());
            newSyllabus.setEndDateEdition(new Date());
            newSyllabus.setEditDate("Ban hành mẫu mới");
            newSyllabus.setStatus("Draft");
            newSyllabus.setTemplateId(currentTemplate);
            newSyllabus.setSubjectId(oldSyllabus.getSubjectId());
            newSyllabus.setLecturerId(oldSyllabus.getLecturerId());
            newSyllabus.setFacultyId(oldSyllabus.getFacultyId());
            newSyllabus.setVersion(currentTemplate.getVersion());
            newSyllabus.setRevision(oldSyllabus.getRevision() != null ? oldSyllabus.getRevision() : 1);
            newSyllabus = this.syllabusRepo.save(newSyllabus);

            if (oldSyllabus.getSyllabusesTrainingprogramsyllabusSet() != null) {
                Set<SyllabusesTrainingprogramsyllabus> newLinks = new HashSet<>();

                for (SyllabusesTrainingprogramsyllabus oldLink : oldSyllabus.getSyllabusesTrainingprogramsyllabusSet()) {
                    SyllabusesTrainingprogramsyllabus newLink = new SyllabusesTrainingprogramsyllabus();

                    newLink.setTrainingProgramId(oldLink.getTrainingProgramId());
                    newLink.setSyllabusId(newSyllabus);

                    newLinks.add(newLink);
                }

                newSyllabus.setSyllabusesTrainingprogramsyllabusSet(newLinks);

                this.syllabusRepo.save(newSyllabus);
            }

            List<SyllabusesMainsection> oldSections = this.mainSectionRepo.findBySyllabusId(oldSyllabus);
            Map<String, SyllabusesMainsection> oldSecMap = new HashMap<>();
            for (SyllabusesMainsection oldSec : oldSections) {
                oldSecMap.put(oldSec.getCode(), oldSec);
            }

            System.out.println("--> Số lượng oldSecMap query được: " + oldSecMap.size());
            System.out.println("--> Keys trong oldSecMap: " + oldSecMap.keySet());

            Map<String, Integer> expectedTypeCounts = new HashMap<>();
            expectedTypeCounts.put("text", 0);
            expectedTypeCounts.put("selection", 0);
            expectedTypeCounts.put("table", 0);
            expectedTypeCounts.put("reference", 0);
            int totalExpectedSubSections = 0;

            for (SyllabusesTemplatemainsection newTplSec : newTemplateSections) {
                System.out.println("Main section Id: " + newTplSec.getCode());
                SyllabusesMainsection newSec = new SyllabusesMainsection();
                newSec.setName(newTplSec.getName());
                newSec.setCreatedDate(new Date());
                newSec.setCode(newTplSec.getCode());
                newSec.setPosition(newTplSec.getPosition());
                newSec.setSyllabusId(newSyllabus);
                newSec = mainSectionRepo.save(newSec);

                String targetSecCode = newTplSec.getCode() != null ? newTplSec.getCode().trim() : "";
                Map<String, SyllabusesSubsection> oldSubMap = new HashMap<>();
                System.out.println("TargetSecCode: " + targetSecCode);

                if (oldSecMap.containsKey(targetSecCode)) {
                    SyllabusesMainsection oldMainSec = oldSecMap.get(targetSecCode);
                    System.out.println("--> ID của oldMainSec: " + oldMainSec.getId() + " | Code: " + oldMainSec.getCode());
                    List<SyllabusesSubsection> oldSubs = this.subSectionRepo.findByMainSectionId(oldMainSec);
                    System.out.println("--> Số lượng oldSubs query được: " + oldSubs.size());
                    for (SyllabusesSubsection oldSub : oldSubs) {
                        if (oldSub.getCode() != null) {
                            oldSubMap.put(oldSub.getCode().trim(), oldSub);
                        }
                    }
                }

                List<SyllabusesTemplatesubsection> newTplSubs = this.templateSubRepo.findByMainSectionId(newTplSec);

                for (SyllabusesTemplatesubsection newTplSub : newTplSubs) {
                    String type = newTplSub.getType().toLowerCase();
                    expectedTypeCounts.put(type, expectedTypeCounts.getOrDefault(type, 0) + 1);
                    totalExpectedSubSections++;

                    SyllabusesSubsection newSub = new SyllabusesSubsection();
                    newSub.setName(newTplSub.getName());
                    newSub.setCode(newTplSub.getCode());
                    newSub.setType(newTplSub.getType());
                    newSub.setPosition(newTplSub.getPosition());
                    newSub.setMainSectionId(newSec);
                    newSub.setCreatedDate(new Date());
                    newSub.setRequiresUpdate(Boolean.FALSE);
                    newSub = subSectionRepo.save(newSub);

                    boolean isCustom = List.of("text", "selection", "table").contains(newTplSub.getType());
                    System.out.println("--> Đang kiểm tra Code: [" + newTplSub.getCode() + "] | Có trong bản cũ không? " + oldSubMap.containsKey(newTplSub.getCode()));
                    System.out.println("--> Danh sách các Code cũ đang có trong Map: " + oldSubMap.keySet());
                    if (oldSubMap.containsKey(newTplSub.getCode())) {
                        SyllabusesSubsection oldSub = oldSubMap.get(newTplSub.getCode());
                        if (isCustom) {
                            CustomSubSectionStrategy strategy = customSubRegistry.get(oldSub.getType());
                            if (strategy != null) {
                                strategy.cloneData(oldSub.getId(), newTplSub.getId(), newSub);
                            }
                        } else {
                            ReferencePlugin plugin = pluginRegistry.get(oldSub.getCode());
                            if (plugin != null) {
                                plugin.processSpecificData(oldSyllabus, newSyllabus, context);
                            }
                            CustomSubSectionStrategy refStrategy = customSubRegistry.get("reference");
                            if (refStrategy != null) {
                                refStrategy.cloneData(oldSub.getId(), newSub);
                            }
                        }
                    } else {
                        CustomSubSectionStrategy strategy = customSubRegistry.get(newTplSub.getType());
                        if (strategy != null) {
                            strategy.initNewData(newTplSub.getId(), newSub);
                        }
                    }
                }
            }

            validateInsertedSubSections(newSyllabus, totalExpectedSubSections, expectedTypeCounts);
        }
    }

    private void validateInsertedSubSections(SyllabusesSyllabus newSyllabus,
            int totalExpected,
            Map<String, Integer> expectedCounts) {
        long actualTotal = this.subSectionRepo.countBySyllabus(newSyllabus);
        if (actualTotal != totalExpected) {
            throw new RuntimeException(String.format(
                    "Lỗi nhân bản đề cương: Tổng số tiểu mục không khớp! Kỳ vọng: %d, Thực tế: %d",
                    totalExpected, actualTotal));
        }

        long actualText = this.textSubSectionRepo.countBySyllabus(newSyllabus);
        long actualSelection = this.selectionSubSectionRepo.countBySyllabus(newSyllabus);
        long actualTable = this.tableSubSectionRepo.countBySyllabus(newSyllabus);
        long actualReference = this.referenceSubSectionRepo.countBySyllabus(newSyllabus);

        if (actualText != expectedCounts.getOrDefault("text", 0)) {
            throw new RuntimeException(String.format(
                    "Lỗi nhân bản đề cương: Thiếu dữ liệu tiểu mục văn bản! Kỳ vọng: %d, Thực tế: %d",
                    expectedCounts.get("text"), actualText));
        }
        if (actualSelection != expectedCounts.getOrDefault("selection", 0)) {
            throw new RuntimeException(String.format(
                    "Lỗi nhân bản đề cương: Thiếu dữ liệu tiểu mục lựa chọn! Kỳ vọng: %d, Thực tế: %d",
                    expectedCounts.get("selection"), actualSelection));
        }
        if (actualTable != expectedCounts.getOrDefault("table", 0)) {
            throw new RuntimeException(String.format(
                    "Lỗi nhân bản đề cương: Thiếu dữ liệu tiểu mục bảng! Kỳ vọng: %d, Thực tế: %d",
                    expectedCounts.get("table"), actualTable));
        }
        if (actualReference != expectedCounts.getOrDefault("reference", 0)) {
            throw new RuntimeException(String.format(
                    "Lỗi nhân bản đề cương: Thiếu dữ liệu tiểu mục tham chiếu! Kỳ vọng: %d, Thực tế: %d",
                    expectedCounts.get("reference"), actualReference));
        }
    }
}
