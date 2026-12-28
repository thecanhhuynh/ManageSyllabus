package com.htc.repository;

import com.htc.pojo.SyllabusesAssessment;
import java.util.List;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.stereotype.Repository;

@Repository
public interface AssessmentRepository extends JpaRepository<SyllabusesAssessment, Long>{
    List<SyllabusesAssessment> findBySyllabusIdId(Long syllabusId);
}
