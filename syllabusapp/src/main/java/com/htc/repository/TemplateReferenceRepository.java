package com.htc.repository;

import com.htc.pojo.SyllabusesReferencesubsection;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.stereotype.Repository;

@Repository
public interface TemplateReferenceRepository extends JpaRepository<SyllabusesReferencesubsection, Long>{
    
}
