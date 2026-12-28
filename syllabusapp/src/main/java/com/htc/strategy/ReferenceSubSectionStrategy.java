package com.htc.strategy;

import com.htc.pojo.SyllabusesReferencesubsection;
import com.htc.pojo.SyllabusesSubsection;
import com.htc.repository.ReferenceSubSectionRepository;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.stereotype.Component;

@Component
public class ReferenceSubSectionStrategy implements CustomSubSectionStrategy {

    @Autowired
    private ReferenceSubSectionRepository refRepo;

    @Override
    public String getType() {
        return "reference";
    }

    @Override
    public void cloneData(Long oldSubId, SyllabusesSubsection savedNewSub) {
        SyllabusesReferencesubsection newRef = new SyllabusesReferencesubsection();
        newRef.setSubsectionPtrId(savedNewSub.getId());
        refRepo.save(newRef);
    }

    @Override
    public void initNewData(Long templateSubId, SyllabusesSubsection newSub) {
        SyllabusesReferencesubsection newRef = new SyllabusesReferencesubsection();
        newRef.setSubsectionPtrId(newSub.getId());
        refRepo.save(newRef);
    }

}
