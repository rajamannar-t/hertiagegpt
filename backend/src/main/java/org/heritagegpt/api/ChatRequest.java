package org.heritagegpt.api;

import java.util.List;
import jakarta.validation.Valid;
import jakarta.validation.constraints.*;

public record ChatRequest(
    @NotBlank @Size(max = 2000) String question,
    @Pattern(regexp = "auto|english|telugu") String language,
    @Min(1) @Max(10) Integer topK,
    @Valid Filters filters,
    @Size(max = 3) List<@NotNull @Valid HistoryTurn> history,
    Boolean itinerary
) {
    public ChatRequest {
        question = question == null ? null : question.strip();
        language = language == null ? "auto" : language;
        topK = topK == null ? 5 : topK;
        filters = filters == null ? new Filters("", "") : filters;
        history = history == null ? List.of() : history;
        itinerary = itinerary != null && itinerary;
    }

    public record Filters(@Size(max = 100) String district, @Size(max = 100) String category) {
        public Filters {
            district = district == null ? "" : district.strip();
            category = category == null ? "" : category.strip();
        }
    }

    public record HistoryTurn(
        @NotBlank @Size(max = 500) String query,
        @Size(max = 5) List<@NotNull @Size(max = 100) String> citedTitles
    ) {
        public HistoryTurn {
            query = query == null ? null : query.strip();
            citedTitles = citedTitles == null ? List.of() : citedTitles;
        }
    }
}
