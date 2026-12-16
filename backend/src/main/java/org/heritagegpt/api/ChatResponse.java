package org.heritagegpt.api;

import java.util.List;

public record ChatResponse(
    String requestId, String question, String answer, String status,
    String retrievalQuery, String answerLanguage, int retrievedCount,
    int generationAttempts, int queryResolutionAttempts, boolean itinerary,
    List<Source> sources, List<MapMarker> mapMarkers
) {
    public record Source(
        int sourceNumber, String title, String sourceFile, String sourceUrl,
        String district, String category, String chunkId, String recordId, String excerpt,
        Double distance, Integer pageNumber, Double latitude, Double longitude,
        String recordType, String sourcePublisher, String sourceLocator, String sourceDate,
        String lastVerified, String reuseNote, String districtAsReported, String locality,
        String districtVerifiedSourceUrl, String historyPeriod
    ) {}

    public record MapMarker(
        String title, Double latitude, Double longitude, String district, List<Integer> sourceNumbers
    ) {}
}
