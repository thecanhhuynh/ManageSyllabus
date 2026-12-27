package com.htc.repository;
import com.htc.pojo.SyllabusesTemplatemainsection;
import com.htc.pojo.SyllabusesTemplatesubsection;
import java.util.List;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.stereotype.Repository;
@Repository
public interface TemplateSubSectionRepository extends JpaRepository<SyllabusesTemplatesubsection, Long>{
    List<SyllabusesTemplatesubsection> findByMainSectionId(SyllabusesTemplatemainsection mainSectionId);
}
