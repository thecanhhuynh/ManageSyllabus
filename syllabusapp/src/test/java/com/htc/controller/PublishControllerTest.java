package com.htc.controller;

import com.htc.service.TemplateCloneService;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.Mockito.doAnswer;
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
        assertEquals("Nhân bản đề cương thành công.", response.getBody());
        verify(cloneService).cloneOutlinesToNewTemplate(10L);
    }

    @Test
    void receivePublishRequest_whenIdIsNull_shouldReturnBadRequest() {
        ResponseEntity<String> response = publishController.receivePublishRequest(null);

        assertEquals(HttpStatus.BAD_REQUEST, response.getStatusCode());
        assertEquals("Mã đề cương mẫu không hợp lệ.", response.getBody());
        verify(cloneService, never()).cloneOutlinesToNewTemplate(org.mockito.ArgumentMatchers.anyLong());
    }

    @Test
    void receivePublishRequest_whenIdIsZero_shouldReturnBadRequest() {
        ResponseEntity<String> response = publishController.receivePublishRequest(0L);

        assertEquals(HttpStatus.BAD_REQUEST, response.getStatusCode());
        assertEquals("Mã đề cương mẫu không hợp lệ.", response.getBody());
        verify(cloneService, never()).cloneOutlinesToNewTemplate(org.mockito.ArgumentMatchers.anyLong());
    }

    @Test
    void receivePublishRequest_whenIdIsNegative_shouldReturnBadRequest() {
        ResponseEntity<String> response = publishController.receivePublishRequest(-5L);

        assertEquals(HttpStatus.BAD_REQUEST, response.getStatusCode());
        assertEquals("Mã đề cương mẫu không hợp lệ.", response.getBody());
        verify(cloneService, never()).cloneOutlinesToNewTemplate(org.mockito.ArgumentMatchers.anyLong());
    }

    @Test
    void receivePublishRequest_whenServiceThrowsRuntimeException_shouldReturnBadRequestWithMessage() {
        doThrow(new RuntimeException("Không tìm thấy đề cương mẫu hiện tại."))
                .when(cloneService).cloneOutlinesToNewTemplate(99L);

        ResponseEntity<String> response = publishController.receivePublishRequest(99L);

        assertEquals(HttpStatus.BAD_REQUEST, response.getStatusCode());
        assertEquals("Không tìm thấy đề cương mẫu hiện tại.", response.getBody());
    }

    @Test
    void receivePublishRequest_whenSameTemplateInFlight_shouldReturnConflict() throws Exception {
        CountDownLatch entered = new CountDownLatch(1);
        CountDownLatch release = new CountDownLatch(1);
        doAnswer(inv -> {
            entered.countDown();
            release.await(5, TimeUnit.SECONDS);
            return null;
        }).when(cloneService).cloneOutlinesToNewTemplate(42L);

        ExecutorService pool = Executors.newSingleThreadExecutor();
        try {
            Future<ResponseEntity<String>> first = pool.submit(() -> publishController.receivePublishRequest(42L));
            assertTrue(entered.await(3, TimeUnit.SECONDS));

            ResponseEntity<String> second = publishController.receivePublishRequest(42L);
            assertEquals(HttpStatus.CONFLICT, second.getStatusCode());

            release.countDown();
            assertEquals(HttpStatus.OK, first.get(5, TimeUnit.SECONDS).getStatusCode());
        } finally {
            pool.shutdownNow();
        }
    }
}
