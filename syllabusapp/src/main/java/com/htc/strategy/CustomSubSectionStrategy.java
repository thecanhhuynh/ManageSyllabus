package com.htc.strategy;

import com.htc.pojo.SyllabusesSubsection;

public interface CustomSubSectionStrategy {
    String getType();
    void cloneData(Long oldSubId, SyllabusesSubsection savedNewSub);

    default void cloneData(Long oldSubId, Long newTplSubId, SyllabusesSubsection savedNewSub) {
        cloneData(oldSubId, savedNewSub);
    }

    void initNewData(Long subId, SyllabusesSubsection newSub);
}
