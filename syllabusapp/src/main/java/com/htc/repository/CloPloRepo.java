package com.htc.repository;

import com.htc.pojo.SyllabusesCloploassociation;
import java.util.List;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.stereotype.Repository;

@Repository
public interface CloPloRepo extends JpaRepository<SyllabusesCloploassociation, Long>{
    List<SyllabusesCloploassociation> findByCloIdId(Long cloId);
}
