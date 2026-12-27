package com.htc.repository;

import com.htc.pojo.SyllabusesSyllabus;
import com.htc.pojo.SyllabusesTemplatesyllabus;
import java.util.List;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.stereotype.Repository;

@Repository
public interface SyllabusRepository extends JpaRepository<SyllabusesSyllabus, Long>{
    List<SyllabusesSyllabus> findByTemplateId(SyllabusesTemplatesyllabus id);
}
