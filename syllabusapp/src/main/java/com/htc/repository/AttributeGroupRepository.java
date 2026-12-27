package com.htc.repository;

import com.htc.pojo.SyllabusesAttributegroup;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.stereotype.Repository;


@Repository
public interface AttributeGroupRepository extends JpaRepository<SyllabusesAttributegroup, Long>{
    
}
