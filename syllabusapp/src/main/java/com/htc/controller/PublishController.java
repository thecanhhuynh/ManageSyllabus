/*
 * Click nbfs://nbhost/SystemFileSystem/Templates/Licenses/license-default.txt to change this license
 * Click nbfs://nbhost/SystemFileSystem/Templates/Classes/Class.java to edit this template
 */
package com.htc.controller;

import com.htc.service.TemplateCloneService;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api")
public class PublishController {

    private final Set<Long> inFlightTemplates = ConcurrentHashMap.newKeySet();

    @Autowired
    private TemplateCloneService cloneService;

    /**
     * Tiếp nhận yêu cầu ban hành mẫu đề cương và chặn xử lý song song trùng ID.
     *
     * @param id mã biểu mẫu cần ban hành
     * @return kết quả nhân bản hoặc 409 Conflict nếu mẫu đang được xử lý
     */
    @PostMapping("/publish-template/{id}")
    public ResponseEntity<String> receivePublishRequest(@PathVariable(value = "id") Long id) {
        if (id == null || id <= 0) {
            return new ResponseEntity<>("Mã đề cương mẫu không hợp lệ.", HttpStatus.BAD_REQUEST);
        }
        if (!inFlightTemplates.add(id)) {
            return new ResponseEntity<>("Đề cương mẫu đang được ban hành, vui lòng đợi.", HttpStatus.CONFLICT);
        }
        try {
            this.cloneService.cloneOutlinesToNewTemplate(id);
            return new ResponseEntity<>("Nhân bản đề cương thành công.", HttpStatus.OK);
        } catch (RuntimeException e) {
            return new ResponseEntity<>(e.getMessage(), HttpStatus.BAD_REQUEST);
        } finally {
            inFlightTemplates.remove(id);
        }
    }
}
