package com.htc.repository;

import com.htc.pojo.SyllabusesMethodcourselearningoutcome;
import java.util.List;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.stereotype.Repository;

@Repository
public interface MethodCloRepository extends JpaRepository<SyllabusesMethodcourselearningoutcome, Long>{
    List<SyllabusesMethodcourselearningoutcome> findByMethodIdId(Long methodId);
}
