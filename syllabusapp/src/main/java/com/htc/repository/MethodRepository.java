package com.htc.repository;

import com.htc.pojo.SyllabusesMethod;
import java.util.List;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.stereotype.Repository;

@Repository
public interface MethodRepository extends JpaRepository<SyllabusesMethod, Long>{
    List<SyllabusesMethod> findByAssessmentIdId(Long assessmentId);
}
