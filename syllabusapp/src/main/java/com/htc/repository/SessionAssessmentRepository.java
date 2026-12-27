package com.htc.repository;

import com.htc.pojo.SyllabusesTeachingsession;
import com.htc.pojo.SyllabusesTeachingsessionassessment;
import java.util.List;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.stereotype.Repository;

@Repository
public interface SessionAssessmentRepository extends JpaRepository<SyllabusesTeachingsessionassessment, Long>{
    List<SyllabusesTeachingsessionassessment> findByTeachingSessionId(SyllabusesTeachingsession s);
}
