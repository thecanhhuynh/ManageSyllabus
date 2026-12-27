package com.htc.repository;

import com.htc.pojo.SyllabusesSelectionsubsection;
import com.htc.pojo.SyllabusesSyllabus;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;
import org.springframework.stereotype.Repository;




@Repository
public interface SelectionSubSectionRepository extends JpaRepository<SyllabusesSelectionsubsection , Long>{
    @Query("SELECT COUNT(s) FROM SyllabusesSelectionsubsection s WHERE s.syllabusesSubsection.mainSectionId.syllabusId = :syllabus")
    long countBySyllabus(@Param("syllabus") SyllabusesSyllabus syllabus);
}
