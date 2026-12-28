package com.htc.repository;

import com.htc.pojo.SyllabusesLecturer;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.stereotype.Repository;

@Repository
public interface LecturerRepository extends JpaRepository<SyllabusesLecturer, Long>{
    
}
