package com.htc.repository;

import com.htc.pojo.SyllabusesTemplatetablesubsection;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.stereotype.Repository;

@Repository
public interface TemplateTableRepository extends JpaRepository<SyllabusesTemplatetablesubsection, Long>{
    
}
