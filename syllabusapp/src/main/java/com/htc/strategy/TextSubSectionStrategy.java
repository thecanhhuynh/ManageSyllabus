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
