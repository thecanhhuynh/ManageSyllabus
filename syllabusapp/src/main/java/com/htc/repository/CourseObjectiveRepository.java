package com.htc.repository;

import com.htc.pojo.SyllabusesCourseobjective;
import java.util.List;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.stereotype.Repository;

@Repository
public interface CourseObjectiveRepository extends JpaRepository<SyllabusesCourseobjective, Long>{
    List<SyllabusesCourseobjective> findBySyllabusIdId(Long syllabusId);
}
