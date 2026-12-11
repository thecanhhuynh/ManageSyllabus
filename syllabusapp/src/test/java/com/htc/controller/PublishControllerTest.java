package com.htc.controller;

import com.htc.service.TemplateCloneService;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.doNothing;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;

@ExtendWith(MockitoExtension.class)
class PublishControllerTest {

    @Mock
    private TemplateCloneService cloneService;

    @InjectMocks
    private PublishController publishController;

    @Test
    void receivePublishRequest_whenIdIsValid_shouldReturnOk() {
        doNothing().when(cloneService).cloneOutlinesToNewTemplate(10L);

        ResponseEntity<String> response = publishController.receivePublishRequest(10L);

        assertEquals(HttpStatus.OK, response.getStatusCode());
        assertEquals("Nhân bản đề cương thành công", response.getBody());
        verify(cloneService).cloneOutlinesToNewTemplate(10L);
    }

    @Test
    void receivePublishRequest_whenIdIsNull_shouldReturnBadRequest() {
        ResponseEntity<String> response = publishController.receivePublishRequest(null);

        assertEquals(HttpStatus.BAD_REQUEST, response.getStatusCode());
        assertEquals("ID Template không hợp lệ", response.getBody());
        verify(cloneService, never()).cloneOutlinesToNewTemplate(org.mockito.ArgumentMatchers.anyLong());
    }

    @Test
    void receivePublishRequest_whenIdIsZero_shouldReturnBadRequest() {
        ResponseEntity<String> response = publishController.receivePublishRequest(0L);

        assertEquals(HttpStatus.BAD_REQUEST, response.getStatusCode());
        assertEquals("ID Template không hợp lệ", response.getBody());
        verify(cloneService, never()).cloneOutlinesToNewTemplate(org.mockito.ArgumentMatchers.anyLong());
    }

    @Test
    void receivePublishRequest_whenIdIsNegative_shouldReturnBadRequest() {
        ResponseEntity<String> response = publishController.receivePublishRequest(-5L);

        assertEquals(HttpStatus.BAD_REQUEST, response.getStatusCode());
        assertEquals("ID Template không hợp lệ", response.getBody());
        verify(cloneService, never()).cloneOutlinesToNewTemplate(org.mockito.ArgumentMatchers.anyLong());
    }

    @Test
    void receivePublishRequest_whenServiceThrowsRuntimeException_shouldReturnBadRequestWithMessage() {
        doThrow(new RuntimeException("Không tìm thấy Template hiện tại"))
                .when(cloneService).cloneOutlinesToNewTemplate(99L);

        ResponseEntity<String> response = publishController.receivePublishRequest(99L);

        assertEquals(HttpStatus.BAD_REQUEST, response.getStatusCode());
        assertEquals("Không tìm thấy Template hiện tại", response.getBody());
    }
}
