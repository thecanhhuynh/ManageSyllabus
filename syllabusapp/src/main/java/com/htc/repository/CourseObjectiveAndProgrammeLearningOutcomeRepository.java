package com.htc.repository;

import com.htc.pojo.SyllabusesCourseobjectiveprogrammelearningoutcome;
import java.util.List;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.stereotype.Repository;

@Repository
public interface CourseObjectiveAndProgrammeLearningOutcomeRepository extends
        JpaRepository<SyllabusesCourseobjectiveprogrammelearningoutcome, Long>{
    List<SyllabusesCourseobjectiveprogrammelearningoutcome> findByCourseObjectiveIdId(Long courseObjectiveId);
}
