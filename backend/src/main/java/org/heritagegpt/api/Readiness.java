package org.heritagegpt.api;

public record Readiness(String status, int indexedChunks, int missingCuratedRecords, String reason) {}
