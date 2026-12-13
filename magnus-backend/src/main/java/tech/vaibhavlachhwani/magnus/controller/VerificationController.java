package tech.vaibhavlachhwani.magnus.controller;

import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.client.RestClientException;
import org.springframework.web.multipart.MultipartFile;
import tech.vaibhavlachhwani.magnus.crypto.HashService;
import tech.vaibhavlachhwani.magnus.dto.DocumentDTO;
import tech.vaibhavlachhwani.magnus.dto.VerificationResultDTO;
import tech.vaibhavlachhwani.magnus.model.Document;
import tech.vaibhavlachhwani.magnus.service.FileStorageService;
import tech.vaibhavlachhwani.magnus.service.MlAnalysisClient;
import tech.vaibhavlachhwani.magnus.service.VerificationService;

import java.io.IOException;
import java.nio.file.Path;
import java.util.Map;
import java.util.Optional;
import java.util.UUID;

@RestController
@RequestMapping("/verify")
public class VerificationController {
    private final HashService hashService;
    private final VerificationService verificationService;
    private final FileStorageService fileStorageService;
    private final MlAnalysisClient mlAnalysisClient;

    public VerificationController(
            HashService hashService,
            VerificationService verificationService,
            FileStorageService fileStorageService,
            MlAnalysisClient mlAnalysisClient
    ) {
        this.hashService = hashService;
        this.verificationService = verificationService;
        this.fileStorageService = fileStorageService;
        this.mlAnalysisClient = mlAnalysisClient;
    }

    @PostMapping()
    public ResponseEntity<VerificationResultDTO> verifyDocumentByHash(
            @RequestParam("file") MultipartFile file
    ) throws IOException {
        String hash = hashService.generateHmac(file.getBytes());

        Optional<Document> doc = verificationService.verifyByHash(hash);

        if (doc.isPresent()) {
            return ResponseEntity.ok(VerificationResultDTO.builder()
                    .authentic(true)
                    .status("AUTHENTIC")
                    .documentId(doc.get().getId())
                    .message("The document is authentic and has not been forged.")
                    .build());
        } else {
            return ResponseEntity.ok(VerificationResultDTO.builder()
                    .authentic(false)
                    .status("NOT AUTHENTIC")
                    .message("The document could not be verified or has been forged.")
                    .build());
        }
    }

    @PostMapping("/analyze")
    public ResponseEntity<?> analyzeDocument(
            @RequestParam("file") MultipartFile file,
            @RequestParam(value = "documentId", required = false) UUID documentId
    ) throws IOException {
        byte[] suspectBytes = file.getBytes();
        String suspectFilename = file.getOriginalFilename();

        try {
            String resultJson;
            if (documentId != null) {
                Optional<Document> docOpt = verificationService.verifyById(documentId);
                if (docOpt.isEmpty()) {
                    return ResponseEntity.status(404).body(Map.of(
                            "message", "No reference document found with the provided ID."
                    ));
                }
                Document refDoc = docOpt.get();
                byte[] refBytes = fileStorageService.readFile(Path.of(refDoc.getFilePath()));
                resultJson = mlAnalysisClient.compareWithReference(
                        refBytes,
                        refDoc.getFileName(),
                        suspectBytes,
                        suspectFilename
                );
            } else {
                resultJson = mlAnalysisClient.analyzeBlind(suspectBytes, suspectFilename);
            }

            return ResponseEntity.ok()
                    .contentType(MediaType.APPLICATION_JSON)
                    .body(resultJson);
        } catch (RestClientException ex) {
            return ResponseEntity.status(503).body(Map.of(
                    "message", "ML analysis service is currently unavailable. Core HMAC verification is unaffected."
            ));
        }
    }

    @GetMapping("/{id}")
    public ResponseEntity<?> verifyDocumentById(@PathVariable UUID id) {
        Optional<Document> doc = verificationService.verifyById(id);

        if (doc.isPresent()) {
            return ResponseEntity.ok(convertToDTO(doc.get()));
        } else {
            return ResponseEntity.status(404).body(VerificationResultDTO.builder()
                    .authentic(false)
                    .status("NOT FOUND")
                    .message("No document found with the provided ID.")
                    .build());
        }
    }

    private DocumentDTO convertToDTO(Document doc) {
        return DocumentDTO.builder()
                .id(doc.getId())
                .fileName(doc.getFileName())
                .hashValue(doc.getHashValue())
                .issueDate(doc.getIssueDate())
                .studentId(doc.getStudent() != null ? doc.getStudent().getId() : null)
                .build();
    }
}
