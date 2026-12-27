package com.htc.repository;

import com.htc.pojo.SyllabusesTemplatetextsubsection;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.stereotype.Repository;

@Repository
public interface TemplateTextRepository extends JpaRepository<SyllabusesTemplatetextsubsection, Long>{
    
}
