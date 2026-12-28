package com.htc.repository;

import com.htc.pojo.SyllabusesSelectionsubsection;
import com.htc.pojo.SyllabusesSubsectionattributevalue;
import java.util.List;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.stereotype.Repository;

@Repository
public interface SubSectionAttributeValueRepository extends JpaRepository<SyllabusesSubsectionattributevalue, Long>{
    List<SyllabusesSubsectionattributevalue> findBySubsectionId(SyllabusesSelectionsubsection subsection);
}
