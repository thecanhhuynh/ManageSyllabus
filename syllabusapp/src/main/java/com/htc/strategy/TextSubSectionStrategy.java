/*
 * Click nbfs://nbhost/SystemFileSystem/Templates/Licenses/license-default.txt to change this license
 * Click nbfs://nbhost/SystemFileSystem/Templates/Classes/Class.java to edit this template
 */
package com.htc.strategy;

import com.htc.pojo.SyllabusesMainsection;
import com.htc.pojo.SyllabusesSubject;
import com.htc.pojo.SyllabusesSubsection;
import com.htc.pojo.SyllabusesSyllabus;
import com.htc.pojo.SyllabusesTemplatetextsubsection;
import com.htc.pojo.SyllabusesTextsubsection;
import com.htc.repository.TemplateTextRepository;
import com.htc.repository.TextSubSectionRepository;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.stereotype.Component;

/**
 * Chiến lược nhân bản và khởi tạo tiểu mục dạng văn bản (text).
 * Tự động đồng bộ nội dung chỉ đọc (readonly) từ bảng SyllabusesSubject
 * đối với các mã cố định như subject_name_vi và subject_code.
 */
@Component
public class TextSubSectionStrategy implements CustomSubSectionStrategy {

    @Autowired
    private TextSubSectionRepository textSubSectionRepo;
    
    @Autowired
    private TemplateTextRepository templateTextRepo;

    @Override
    public String getType() {
        return "text";
    }

    @Override
    public void cloneData(Long oldSubId, SyllabusesSubsection savedNewSub) {
        cloneData(oldSubId, null, savedNewSub);
    }

    /**
     * Clone nội dung text từ đề cương cũ, ưu tiên display_mode và place_holder từ template mới.
     * Riêng subject_name_vi và subject_code luôn lấy từ SyllabusesSubject với display_mode = readonly.
     *
     * @param oldSubId ID tiểu mục cũ
     * @param newTplSubId ID tiểu mục trên template mới
     * @param savedNewSub tiểu mục đích đã lưu
     */
    @Override
    public void cloneData(Long oldSubId, Long newTplSubId, SyllabusesSubsection savedNewSub) {
        SyllabusesTextsubsection oldText = this.textSubSectionRepo.findById(oldSubId)
            .orElseThrow(() -> new RuntimeException(
                "Lỗi Clone Data: Không tìm thấy bản ghi SyllabusesTextsubsection với ID = [" + oldSubId + "]"
            ));
        SyllabusesTemplatetextsubsection newTplText = newTplSubId != null
            ? this.templateTextRepo.findById(newTplSubId).orElse(null)
            : null;

        SyllabusesTextsubsection newText = new SyllabusesTextsubsection();
        newText.setSubsectionPtrId(savedNewSub.getId());
        boolean subjectLinked = isSubjectLinkedCode(savedNewSub.getCode());
        newText.setContent(subjectLinked ? resolveSubjectLinkedContent(savedNewSub) : oldText.getContent());
        newText.setDisplayMode(subjectLinked ? "readonly" : resolveDisplayMode(newTplText, oldText));
        newText.setPlaceHolder(resolvePlaceHolder(newTplText, oldText));

        this.textSubSectionRepo.save(newText);
    }

    /**
     * Khởi tạo dữ liệu text mặc định cho tiểu mục mới thêm từ template.
     * Tự động điền dữ liệu chỉ đọc từ SyllabusesSubject cho subject_name_vi và subject_code.
     *
     * @param subId ID tiểu mục trên template
     * @param newSub tiểu mục đích trên đề cương mới
     */
    @Override
    public void initNewData(Long subId, SyllabusesSubsection newSub) {
        SyllabusesTemplatetextsubsection subText = this.templateTextRepo.findById(subId).orElse(null);
        if (subText == null) {
            return;
        }
        SyllabusesTextsubsection textSub = new SyllabusesTextsubsection();
        textSub.setSubsectionPtrId(newSub.getId());
        boolean subjectLinked = isSubjectLinkedCode(newSub.getCode());
        textSub.setContent(subjectLinked ? resolveSubjectLinkedContent(newSub) : "");
        textSub.setDisplayMode(subjectLinked ? "readonly" : (hasText(subText.getDisplayMode()) ? subText.getDisplayMode() : "textarea"));
        textSub.setPlaceHolder(hasText(subText.getPlaceHolder()) ? subText.getPlaceHolder() : "");
        this.textSubSectionRepo.save(textSub);
    }

    private boolean isSubjectLinkedCode(String code) {
        return "subject_name_vi".equals(code) || "subject_code".equals(code);
    }

    private String resolveSubjectLinkedContent(SyllabusesSubsection sub) {
        if (sub == null) {
            return "";
        }
        SyllabusesMainsection mainSec = sub.getMainSectionId();
        SyllabusesSyllabus syllabus = mainSec != null ? mainSec.getSyllabusId() : null;
        SyllabusesSubject subject = syllabus != null ? syllabus.getSubjectId() : null;
        if (subject == null) {
            return "";
        }
        if ("subject_name_vi".equals(sub.getCode())) {
            return subject.getName() != null ? subject.getName() : "";
        }
        return subject.getCode() != null ? subject.getCode() : "";
    }

    private String resolveDisplayMode(SyllabusesTemplatetextsubsection newTplText, SyllabusesTextsubsection oldText) {
        if (newTplText != null && hasText(newTplText.getDisplayMode())) {
            return newTplText.getDisplayMode();
        }
        if (hasText(oldText.getDisplayMode())) {
            return oldText.getDisplayMode();
        }
        return "textarea";
    }

    private String resolvePlaceHolder(SyllabusesTemplatetextsubsection newTplText, SyllabusesTextsubsection oldText) {
        if (newTplText != null && hasText(newTplText.getPlaceHolder())) {
            return newTplText.getPlaceHolder();
        }
        return hasText(oldText.getPlaceHolder()) ? oldText.getPlaceHolder() : "";
    }

    private boolean hasText(String value) {
        return value != null && !value.isBlank();
    }

}
