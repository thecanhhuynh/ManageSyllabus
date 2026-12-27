package com.htc.repository;

import com.htc.pojo.SyllabusesTeachingsession;
import com.htc.pojo.SyllabusesTeachingsessioncourselearningoutcome;
import java.util.List;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.stereotype.Repository;

@Repository
public interface SessionCloRepository extends JpaRepository<SyllabusesTeachingsessioncourselearningoutcome, Long>{
    List<SyllabusesTeachingsessioncourselearningoutcome> findByTeachingSessionId(SyllabusesTeachingsession s);
}
