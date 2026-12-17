package org.heritagegpt.api;

import jakarta.servlet.http.HttpServletRequest;
import org.springframework.http.ResponseEntity;
import org.springframework.dao.DataAccessException;
import org.springframework.http.converter.HttpMessageNotReadableException;
import org.springframework.web.bind.MethodArgumentNotValidException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
public class ApiExceptionHandler {
    @ExceptionHandler({MethodArgumentNotValidException.class, HttpMessageNotReadableException.class})
    public ResponseEntity<ApiError> invalidRequest(Exception ex, HttpServletRequest request) {
        return ResponseEntity.badRequest().body(new ApiError("INVALID_REQUEST",
            "Check the required fields and input limits.", RequestIdFilter.id(request)));
    }

    @ExceptionHandler(DataAccessException.class)
    public ResponseEntity<ApiError> databaseUnavailable(DataAccessException ex, HttpServletRequest request) {
        return ResponseEntity.status(503).body(new ApiError("AUTH_DB_UNAVAILABLE",
            "The account database is unavailable. Please try again.", RequestIdFilter.id(request)));
    }

    @ExceptionHandler(GatewayException.class)
    public ResponseEntity<ApiError> gateway(GatewayException ex, HttpServletRequest request) {
        return ResponseEntity.status(ex.status()).body(new ApiError(ex.code(), ex.getMessage(),
            RequestIdFilter.id(request)));
    }
}
