package com.htc.repository;

import com.htc.pojo.SyllabusesSyllabus;
import com.htc.pojo.SyllabusesTeachingsession;
import java.util.List;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.stereotype.Repository;

@Repository
public interface TeachingSessionRepository extends JpaRepository<SyllabusesTeachingsession, Long>{
    List<SyllabusesTeachingsession> findBySyllabusId(SyllabusesSyllabus s);
}
