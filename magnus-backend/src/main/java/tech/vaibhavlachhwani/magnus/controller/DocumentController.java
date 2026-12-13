package tech.vaibhavlachhwani.magnus.controller;

import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.multipart.MultipartFile;
import tech.vaibhavlachhwani.magnus.crypto.HashService;
import tech.vaibhavlachhwani.magnus.dto.DocumentDTO;
import tech.vaibhavlachhwani.magnus.model.Document;
import tech.vaibhavlachhwani.magnus.service.DocumentService;
import tech.vaibhavlachhwani.magnus.service.FileStorageService;

import java.io.IOException;
import java.nio.file.Path;
import java.util.List;
import java.util.Optional;
import java.util.UUID;

@RestController
@RequestMapping("/documents")
public class DocumentController {
    private final FileStorageService fileStorageService;
    private final HashService hashService;
    private final DocumentService documentService;

    public DocumentController(FileStorageService fileStorageService, HashService hashService, DocumentService documentService) {
        this.fileStorageService = fileStorageService;
        this.hashService = hashService;
        this.documentService = documentService;
    }

    @PostMapping("/upload")
    public ResponseEntity<DocumentDTO> uploadDocument(
            @RequestParam("file") MultipartFile file,
            @RequestParam("studentId") UUID studentId
    ) throws IOException {
        byte[] fileBytes = file.getBytes();
        String hash = hashService.generateHmac(fileBytes);

        String path = fileStorageService.storeFile(file);

        Document doc = documentService.saveDocument(
                file.getOriginalFilename(),
                path,
                hash,
                studentId
        );

        return ResponseEntity.ok(convertToDTO(doc));
    }

    @GetMapping("/student/{studentId}")
    public ResponseEntity<List<DocumentDTO>> getDocumentsByStudent(@PathVariable UUID studentId) {
        List<DocumentDTO> docs = documentService.getDocumentsByStudent(studentId)
                .stream()
                .map(this::convertToDTO)
                .toList();
        return ResponseEntity.ok(docs);
    }

    @GetMapping("/{id}/download")
    public ResponseEntity<byte[]> downloadDocument(@PathVariable UUID id) throws IOException {
        Optional<Document> docOpt = documentService.getDocumentById(id);
        if (docOpt.isEmpty()) {
            return ResponseEntity.notFound().build();
        }
        Document doc = docOpt.get();
        byte[] bytes = fileStorageService.readFile(Path.of(doc.getFilePath()));
        String fileName = (doc.getFileName() != null && !doc.getFileName().isBlank())
                ? doc.getFileName().replaceAll("[\\r\\n\"]", "_")
                : "document";
        return ResponseEntity.ok()
                .header(HttpHeaders.CONTENT_DISPOSITION, "attachment; filename=\"" + fileName + "\"")
                .contentType(MediaType.APPLICATION_OCTET_STREAM)
                .body(bytes);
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
