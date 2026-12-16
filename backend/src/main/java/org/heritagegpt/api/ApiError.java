package org.heritagegpt.api;

public record ApiError(String code, String message, String requestId) {}
