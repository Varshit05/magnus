import React from 'react';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { useMutation } from "@tanstack/react-query"
import { verificationService } from "@/api/services"
import { useToast } from "@/hooks/use-toast"
import { Badge } from "@/components/ui/badge"
import { ShieldCheck, Search, FileSearch, CheckCircle2, XCircle, Info, Calendar, Hash, ScanSearch, AlertTriangle } from "lucide-react"
import type { VerificationResultDTO, DocumentDTO, MlAnalysisResponseDTO } from "@/types"

export const VerifyPage: React.FC = () => {
  const { toast } = useToast();
  const [docId, setDocId] = React.useState("");
  const [referenceDocId, setReferenceDocId] = React.useState("");
  const [file, setFile] = React.useState<File | null>(null);
  const [verifyResult, setVerifyResult] = React.useState<VerificationResultDTO | null>(null);
  const [docDetails, setDocDetails] = React.useState<DocumentDTO | null>(null);
  const [analysisResult, setAnalysisResult] = React.useState<MlAnalysisResponseDTO | null>(null);
  const [showHeatmap, setShowHeatmap] = React.useState(true);

  const verifyFileMutation = useMutation({
    mutationFn: (file: File) => verificationService.verifyByFile(file),
    onSuccess: (data) => {
      setVerifyResult(data);
      setAnalysisResult(null);
      if (data.authentic) {
        toast({ title: "Verification Passed", description: "This document is authentic." });
      } else {
        toast({ variant: "destructive", title: "Verification Failed", description: data.message });
      }
    },
  });

  const analyzeMutation = useMutation({
    mutationFn: ({ file, refId }: { file: File; refId?: string }) =>
      verificationService.analyzeForgery(file, refId),
    onSuccess: (data) => {
      setAnalysisResult(data);
      setShowHeatmap(true);
      toast({
        title: "Forgery Analysis Complete",
        description: data.suspected_tamper
          ? `Detected potential tampering (${data.mode} mode).`
          : "No strong visual anomalies detected.",
      });
    },
    onError: (err: any) => {
      const msg = err?.response?.data?.message || "Could not run ML analysis.";
      toast({ variant: "destructive", title: "Analysis Unavailable", description: msg });
    },
  });

  const getDetailsMutation = useMutation({
    mutationFn: (id: string) => verificationService.getById(id),
    onSuccess: (data) => {
      setDocDetails(data);
      setVerifyResult({ authentic: true, status: "AUTHENTIC", message: "Found in system" });
    },
    onError: () => {
      setDocDetails(null);
      setVerifyResult({ authentic: false, status: "NOT_FOUND", message: "Document ID not found in our records." });
      toast({ variant: "destructive", title: "Not Found", description: "Could not find a document with that ID." });
    },
  });

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files && e.target.files[0]) {
      setFile(e.target.files[0]);
      setVerifyResult(null);
      setDocDetails(null);
      setAnalysisResult(null);
    }
  };

  const handleVerifyFile = () => {
    if (file) verifyFileMutation.mutate(file);
  };

  const handleAnalyzeForgery = () => {
    if (file) {
      analyzeMutation.mutate({
        file,
        refId: referenceDocId.trim() || undefined,
      });
    }
  };

  const handleVerifyId = () => {
    if (docId) getDetailsMutation.mutate(docId);
  };

  return (
    <div className="max-w-4xl mx-auto space-y-6 animate-in fade-in slide-in-from-bottom-4 duration-500">
      <div className="text-center space-y-2 mb-8">
        <h2 className="text-3xl font-bold tracking-tight">Authenticity Verification</h2>
        <p className="text-muted-foreground">Verify the integrity and origin of academic documents</p>
      </div>

      <Tabs defaultValue="upload" className="w-full">
        <TabsList className="grid w-full grid-cols-2 h-12 bg-background/50 border border-border">
          <TabsTrigger value="upload" className="data-[state=active]:bg-primary data-[state=active]:text-primary-foreground">
            <FileSearch className="w-4 h-4 mr-2" />
            Verify by File
          </TabsTrigger>
          <TabsTrigger value="id" className="data-[state=active]:bg-primary data-[state=active]:text-primary-foreground">
            <Search className="w-4 h-4 mr-2" />
            Verify by ID
          </TabsTrigger>
        </TabsList>

        <TabsContent value="upload" className="mt-6 space-y-6">
          <Card className="bg-card border-border shadow-xl">
            <CardHeader>
              <CardTitle>File Authenticity Check</CardTitle>
              <CardDescription>Upload a document to verify its cryptographic signature</CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
               <div 
                className={`border-2 border-dashed rounded-xl p-10 text-center transition-all ${
                  file ? "border-primary bg-primary/5" : "border-border hover:border-primary/50"
                }`}
                onDragOver={(e) => e.preventDefault()}
                onDrop={(e) => {
                  e.preventDefault();
                  if (e.dataTransfer.files && e.dataTransfer.files[0]) {
                    setFile(e.dataTransfer.files[0]);
                    setVerifyResult(null);
                    setDocDetails(null);
                    setAnalysisResult(null);
                  }
                }}
              >
                <input type="file" id="verify-upload" className="hidden" onChange={handleFileChange} />
                <label htmlFor="verify-upload" className="cursor-pointer space-y-3 block">
                  <div className="mx-auto w-12 h-12 rounded-full bg-primary/10 flex items-center justify-center">
                    <ShieldCheck className={`w-6 h-6 ${file ? "text-primary" : "text-muted-foreground"}`} />
                  </div>
                  <p className="font-medium">{file ? file.name : "Drop document here to verify"}</p>
                </label>
              </div>
              <Button 
                className="w-full" 
                onClick={handleVerifyFile} 
                disabled={verifyFileMutation.isPending || !file}
              >
                {verifyFileMutation.isPending ? "Verifying..." : "Run Authenticity Check"}
              </Button>
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="id" className="mt-6 space-y-6">
          <Card className="bg-card border-border shadow-xl">
            <CardHeader>
              <CardTitle>ID Lookup</CardTitle>
              <CardDescription>Enter the document UUID to fetch its metadata</CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="flex gap-2">
                <Input 
                  placeholder="e.g. 550e8400-e29b-41d4-a716-446655440000" 
                  value={docId}
                  onChange={(e) => setDocId(e.target.value)}
                  className="bg-background/50"
                />
                <Button onClick={handleVerifyId} disabled={getDetailsMutation.isPending || !docId}>
                   {getDetailsMutation.isPending ? "Searching..." : "Lookup"}
                </Button>
              </div>
            </CardContent>
          </Card>
        </TabsContent>
      </Tabs>

      {verifyResult && (
        <div className="animate-in fade-in zoom-in-95 duration-500">
           {verifyResult.authentic ? (
             <Card className="border-green-500/50 bg-green-500/5">
                <CardHeader className="flex flex-row items-center gap-4">
                  <div className="p-2 rounded-full bg-green-500/20">
                    <CheckCircle2 className="w-8 h-8 text-green-500" />
                  </div>
                  <div>
                    <CardTitle className="text-green-500 text-xl">AUTHENTIC DOCUMENT</CardTitle>
                    <CardDescription className="text-green-500/70">Cryptographic match found in system</CardDescription>
                  </div>
                </CardHeader>
                <CardContent className="grid gap-4 md:grid-cols-2">
                   {docDetails && (
                     <>
                        <div className="flex items-start gap-3 p-3 rounded-lg bg-background/40">
                          <Calendar className="w-5 h-5 text-primary shrink-0 mt-0.5" />
                          <div>
                            <span className="text-[10px] uppercase font-bold text-muted-foreground">Issue Date</span>
                            <p className="text-sm font-medium">{new Date(docDetails.issueDate).toLocaleString()}</p>
                          </div>
                        </div>
                        <div className="flex items-start gap-3 p-3 rounded-lg bg-background/40">
                          <Hash className="w-5 h-5 text-primary shrink-0 mt-0.5" />
                          <div>
                            <span className="text-[10px] uppercase font-bold text-muted-foreground">Digital Signature</span>
                            <p className="text-sm font-mono truncate w-48">{docDetails.hashValue}</p>
                          </div>
                        </div>
                        <div className="flex items-start gap-3 p-3 rounded-lg bg-background/40 col-span-2">
                          <Info className="w-5 h-5 text-primary shrink-0 mt-0.5" />
                          <div>
                            <span className="text-[10px] uppercase font-bold text-muted-foreground">Verification Message</span>
                            <p className="text-sm">{verifyResult.message}</p>
                          </div>
                        </div>
                     </>
                   )}
                </CardContent>
             </Card>
           ) : (
             <Card className="border-red-500/50 bg-red-500/5">
                <CardHeader className="flex flex-row items-center gap-4">
                   <div className="p-2 rounded-full bg-red-500/20">
                    <XCircle className="w-8 h-8 text-red-500" />
                  </div>
                  <div>
                    <CardTitle className="text-red-500 text-xl">VERIFICATION FAILED</CardTitle>
                    <CardDescription className="text-red-500/70">No matching record or modified content</CardDescription>
                  </div>
                </CardHeader>
                <CardContent className="space-y-4">
                  <p className="text-sm font-medium">{verifyResult.message}</p>

                  {file && (
                    <div className="pt-3 border-t border-red-500/20 space-y-3">
                      <div className="flex flex-col sm:flex-row gap-2">
                        <Input
                          placeholder="Optional: Reference Document UUID (for higher-accuracy diff)"
                          value={referenceDocId}
                          onChange={(e) => setReferenceDocId(e.target.value)}
                          className="bg-background/60"
                        />
                        <Button
                          variant="outline"
                          onClick={handleAnalyzeForgery}
                          disabled={analyzeMutation.isPending}
                          className="shrink-0"
                        >
                          <ScanSearch className="w-4 h-4 mr-2" />
                          {analyzeMutation.isPending ? "Analyzing..." : "Analyze Forged Regions"}
                        </Button>
                      </div>
                      <p className="text-xs text-muted-foreground">
                        Leave the UUID blank for blind forensic analysis (ELA + noise residual), or enter the issued Document UUID to compare directly against the stored original.
                      </p>
                    </div>
                  )}
                </CardContent>
             </Card>
           )}
        </div>
      )}

      {analysisResult && (
        <Card className="border-amber-500/40 bg-card shadow-xl animate-in fade-in slide-in-from-bottom-4 duration-500">
          <CardHeader className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
            <div className="flex items-start gap-3">
              <div className="p-2 rounded-full bg-amber-500/15">
                <AlertTriangle className="w-6 h-6 text-amber-500" />
              </div>
              <div>
                <CardTitle className="text-lg">Forgery Localization Report</CardTitle>
                <CardDescription>{analysisResult.disclaimer}</CardDescription>
              </div>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              <Badge variant="outline">Mode: {analysisResult.mode}</Badge>
              <Badge variant={analysisResult.suspected_tamper ? "destructive" : "secondary"}>
                Confidence: {Math.round(analysisResult.confidence * 100)}%
              </Badge>
            </div>
          </CardHeader>
          <CardContent className="space-y-6">
            {analysisResult.signals.length > 0 && (
              <div className="flex flex-wrap gap-2">
                {analysisResult.signals.map((sig) => (
                  <Badge key={sig} variant="secondary" className="font-mono text-xs">
                    {sig}
                  </Badge>
                ))}
              </div>
            )}

            <div className="flex items-center justify-end gap-2">
              <Button
                size="sm"
                variant={showHeatmap ? "default" : "outline"}
                onClick={() => setShowHeatmap(true)}
              >
                Heatmap Overlay
              </Button>
              <Button
                size="sm"
                variant={!showHeatmap ? "default" : "outline"}
                onClick={() => setShowHeatmap(false)}
              >
                {analysisResult.mode === "reference" ? "Stored Original" : "Original Page"}
              </Button>
            </div>

            {analysisResult.pages.map((p) => (
              <div key={p.page} className="space-y-3 border border-border rounded-lg p-4 bg-background/30">
                <div className="flex items-center justify-between text-sm">
                  <span className="font-semibold">Page {p.page}</span>
                  <div className="flex items-center gap-3 text-muted-foreground">
                    {typeof p.text_similarity === "number" && (
                      <span>Text similarity: {Math.round(p.text_similarity * 100)}%</span>
                    )}
                    <span>Score: {Math.round(p.score * 100)}%</span>
                  </div>
                </div>

                <div className="overflow-auto rounded-md border border-border bg-black/20">
                  <img
                    src={showHeatmap ? p.heatmap_data_uri : p.original_data_uri}
                    alt={`Page ${p.page} ${showHeatmap ? "tamper heatmap" : "original"}`}
                    className="w-full h-auto max-h-[600px] object-contain mx-auto"
                  />
                </div>

                {p.regions.length > 0 ? (
                  <div className="grid gap-2 sm:grid-cols-2">
                    {p.regions.map((r, idx) => (
                      <div
                        key={idx}
                        className="flex items-center justify-between p-2.5 rounded-md border border-red-500/20 bg-red-500/5 text-xs"
                      >
                        <div>
                          <p className="font-medium">{r.area_label.replaceAll("_", " ")}</p>
                          <p className="text-muted-foreground font-mono">
                            x:{r.x}, y:{r.y} ({r.w}×{r.h})
                          </p>
                        </div>
                        <Badge variant="destructive">{Math.round(r.score * 100)}%</Badge>
                      </div>
                    ))}
                  </div>
                ) : (
                  <p className="text-xs text-muted-foreground">
                    No localized suspicious regions exceeded the display threshold on this page.
                  </p>
                )}
              </div>
            ))}
          </CardContent>
        </Card>
      )}
    </div>
  )
}
