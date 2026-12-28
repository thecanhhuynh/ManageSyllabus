package com.htc.repository;

import com.htc.pojo.SyllabusesTemplatesyllabus;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.stereotype.Repository;

@Repository
public interface TemplateSyllabusRepository extends JpaRepository<SyllabusesTemplatesyllabus , Long>{

}
