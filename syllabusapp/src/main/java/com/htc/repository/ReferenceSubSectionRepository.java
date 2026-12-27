package com.htc.repository;

import com.htc.pojo.SyllabusesReferencesubsection;
import com.htc.pojo.SyllabusesSyllabus;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;
import org.springframework.stereotype.Repository;

@Repository
public interface ReferenceSubSectionRepository extends JpaRepository<SyllabusesReferencesubsection, Long>{
    @Query("SELECT COUNT(r) FROM SyllabusesReferencesubsection r WHERE r.syllabusesSubsection.mainSectionId.syllabusId = :syllabus")
    long countBySyllabus(@Param("syllabus") SyllabusesSyllabus syllabus);
}
