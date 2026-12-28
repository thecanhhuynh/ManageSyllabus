package com.htc.repository;

import com.htc.pojo.SyllabusesCourselearningoutcome;
import java.util.List;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.stereotype.Repository;

@Repository
public interface CourseLearningOutcomeRepository extends JpaRepository<SyllabusesCourselearningoutcome, Long>{
    List<SyllabusesCourselearningoutcome> findByCourseObjectiveIdId(Long courseObjectiveId);
}
