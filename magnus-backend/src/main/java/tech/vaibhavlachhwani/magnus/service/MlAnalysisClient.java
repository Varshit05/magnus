package tech.vaibhavlachhwani.magnus.service;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.core.io.ByteArrayResource;
import org.springframework.http.MediaType;
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.stereotype.Service;
import org.springframework.util.LinkedMultiValueMap;
import org.springframework.util.MultiValueMap;
import org.springframework.web.client.RestTemplate;
import org.springframework.http.HttpEntity;
import org.springframework.http.HttpHeaders;
import org.springframework.http.ResponseEntity;

@Service
public class MlAnalysisClient {

    private final RestTemplate restTemplate;
    private final String mlServiceUrl;

    public MlAnalysisClient(@Value("${ml.service.url:http://localhost:8000}") String mlServiceUrl) {
        this.mlServiceUrl = mlServiceUrl.endsWith("/")
                ? mlServiceUrl.substring(0, mlServiceUrl.length() - 1)
                : mlServiceUrl;

        SimpleClientHttpRequestFactory factory = new SimpleClientHttpRequestFactory();
        factory.setConnectTimeout(5000);
        factory.setReadTimeout(20000);
        this.restTemplate = new RestTemplate(factory);
    }

    public String analyzeBlind(byte[] fileBytes, String filename) {
        MultiValueMap<String, Object> body = new LinkedMultiValueMap<>();
        body.add("file", asNamedResource(fileBytes, filename, "document"));
        return postMultipart("/api/v1/analyze", body);
    }

    public String compareWithReference(
            byte[] referenceBytes,
            String referenceFilename,
            byte[] suspectBytes,
            String suspectFilename
    ) {
        MultiValueMap<String, Object> body = new LinkedMultiValueMap<>();
        body.add("reference_file", asNamedResource(referenceBytes, referenceFilename, "reference"));
        body.add("suspect_file", asNamedResource(suspectBytes, suspectFilename, "suspect"));
        return postMultipart("/api/v1/compare", body);
    }

    private String postMultipart(String path, MultiValueMap<String, Object> body) {
        HttpHeaders headers = new HttpHeaders();
        headers.setContentType(MediaType.MULTIPART_FORM_DATA);
        HttpEntity<MultiValueMap<String, Object>> requestEntity = new HttpEntity<>(body, headers);

        ResponseEntity<String> response = restTemplate.postForEntity(
                mlServiceUrl + path,
                requestEntity,
                String.class
        );
        return response.getBody();
    }

    private ByteArrayResource asNamedResource(byte[] bytes, String filename, String fallbackName) {
        String safeName = (filename == null || filename.isBlank()) ? fallbackName : filename;
        return new ByteArrayResource(bytes) {
            @Override
            public String getFilename() {
                return safeName;
            }
        };
    }
}
