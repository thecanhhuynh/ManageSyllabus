package com.htc.repository;

import com.htc.pojo.SyllabusesTemplateselectionsubsection;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.stereotype.Repository;

@Repository
public interface TemplateSelectionRepository extends JpaRepository<SyllabusesTemplateselectionsubsection, Long>{
    
}
