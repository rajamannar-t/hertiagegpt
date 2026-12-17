package org.heritagegpt.api;

import jakarta.servlet.http.Cookie;
import java.util.UUID;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;
import org.springframework.test.web.servlet.request.MockHttpServletRequestBuilder;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

record TestSession(Cookie session, Cookie csrf) {
    static Cookie cookie(MvcResult result, String name) {
        String prefix = name + "=";
        return result.getResponse().getHeaders("Set-Cookie").stream()
            .filter(header -> header.startsWith(prefix))
            .map(header -> new Cookie(name, header.substring(prefix.length()).split(";", 2)[0]))
            .filter(c -> !c.getValue().isEmpty()).findFirst()
            .orElseThrow(() -> new AssertionError("Missing cookie " + name));
    }

    static Cookie csrf(MockMvc mvc) throws Exception {
        return cookie(mvc.perform(get("/api/auth/csrf")).andExpect(status().isNoContent()).andReturn(), "XSRF-TOKEN");
    }

    static MockHttpServletRequestBuilder withCsrf(MockHttpServletRequestBuilder builder, Cookie csrf) {
        return builder.cookie(csrf).header("X-XSRF-TOKEN", csrf.getValue());
    }

    static TestSession register(MockMvc mvc) throws Exception {
        String email = "test-" + UUID.randomUUID() + "@example.test";
        Cookie initial = csrf(mvc);
        MvcResult result = mvc.perform(withCsrf(post("/api/auth/register"), initial)
            .contentType("application/json").content("""
                {"displayName":"Fixture","email":"%s","password":"test-password-123"}
                """.formatted(email))).andExpect(status().isCreated()).andReturn();
        return new TestSession(cookie(result, "HERITAGE_SESSION"), csrf(mvc));
    }

    MockHttpServletRequestBuilder authorize(MockHttpServletRequestBuilder builder) {
        return withCsrf(builder.cookie(session), csrf);
    }
}
