"use client";

import { useEffect, useState, useRef } from "react";
import Link from "next/link";
import { listNotebooks, Notebook } from "@/lib/api/context-packs";
import {
  fetchPodcastProfiles,
  createPodcastEpisode,
  listPodcastEpisodes,
  getPodcastEpisode,
  generatePodcastAudio,
  getPodcastAudioUrl,
  EpisodeProfile,
  SpeakerProfile,
  Episode,
  DialogueEntry
} from "@/lib/api/podcast";
import {
  Play,
  Sparkles,
  ArrowLeft,
  Volume2,
  Loader2,
  CheckCircle,
  AlertCircle,
  FileAudio,
  Radio,
  FileText,
  User,
  ExternalLink,
  MessageSquare
} from "lucide-react";
import { AssistantAnswer } from "@/components/AssistantAnswer";

export default function PodcastPage() {
  const [notebooks, setNotebooks] = useState<Notebook[]>([]);
  const [selectedNotebookId, setSelectedNotebookId] = useState("");
  
  const [epProfiles, setEpProfiles] = useState<EpisodeProfile[]>([]);
  const [selectedEpProfile, setSelectedEpProfile] = useState<EpisodeProfile | null>(null);
  const [briefing, setBriefing] = useState("");
  
  const [episodes, setEpisodes] = useState<Episode[]>([]);
  const [selectedEpisode, setSelectedEpisode] = useState<Episode | null>(null);
  
  // States for creation & polling
  const [creating, setCreating] = useState(false);
  const [statusMessage, setStatusMessage] = useState("");
  const [generatingAudio, setGeneratingAudio] = useState(false);
  
  const pollingRef = useRef<NodeJS.Timeout | null>(null);

  useEffect(() => {
    async function loadData() {
      try {
        const [nbs, profiles, eps] = await Promise.all([
          listNotebooks(),
          fetchPodcastProfiles(),
          listPodcastEpisodes()
        ]);
        
        setNotebooks(nbs);
        if (nbs.length > 0) setSelectedNotebookId(nbs[0].id);
        
        setEpProfiles(profiles.episode_profiles);
        if (profiles.episode_profiles.length > 0) {
          setSelectedEpProfile(profiles.episode_profiles[0]);
          setBriefing(profiles.episode_profiles[0].default_briefing);
        }
        
        setEpisodes(eps);
        if (eps.length > 0) {
          setSelectedEpisode(eps[0]);
        }
      } catch (err) {
        console.error("Failed to load podcast configurations", err);
      }
    }
    loadData();
    
    return () => {
      if (pollingRef.current) clearInterval(pollingRef.current);
    };
  }, []);

  const handleProfileChange = (profileName: string) => {
    const prof = epProfiles.find(p => p.name === profileName) || null;
    setSelectedEpProfile(prof);
    if (prof) {
      setBriefing(prof.default_briefing);
    }
  };

  const handleCreatePodcast = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedEpProfile) return;
    
    setCreating(true);
    setStatusMessage("Đang khởi tạo tập podcast...");
    setSelectedEpisode(null);
    
    try {
      // The backend expands this notebook into its full source and note content.
      const ep = await createPodcastEpisode(
        selectedEpProfile.id,
        briefing,
        selectedNotebookId
      );
      
      // Start polling status
      startPollingEpisode(ep.id);
    } catch (err) {
      console.error(err);
      setStatusMessage("Lỗi khi gửi yêu cầu khởi tạo.");
      setCreating(false);
    }
  };

  const startPollingEpisode = (episodeId: string) => {
    if (pollingRef.current) clearInterval(pollingRef.current);
    
    pollingRef.current = setInterval(async () => {
      try {
        const ep = await getPodcastEpisode(episodeId);
        setSelectedEpisode(ep);
        
        const content = ep.content || "";
        if (content.startsWith("Lỗi sinh nội dung")) {
          setStatusMessage("Thất bại: " + content);
          setCreating(false);
          if (pollingRef.current) clearInterval(pollingRef.current);
        } else if (!content.startsWith("Đang")) {
          // Completed
          setStatusMessage("Đã sinh kịch bản thành công!");
          setCreating(false);
          if (pollingRef.current) clearInterval(pollingRef.current);
          
          // Refresh list
          const eps = await listPodcastEpisodes();
          setEpisodes(eps);
        } else {
          // In progress
          setStatusMessage(content);
        }
      } catch (err) {
        console.error("Polling error", err);
      }
    }, 2500);
  };

  const [notification, setNotification] = useState<{
    type: "success" | "error";
    title: string;
    message: string;
    detail?: string;
  } | null>(null);

  const handleGenerateAudio = async () => {
    if (!selectedEpisode) return;
    setGeneratingAudio(true);
    setNotification(null);
    try {
      await generatePodcastAudio(selectedEpisode.id);
      
      // Reload episode to get audio path
      const ep = await getPodcastEpisode(selectedEpisode.id);
      setSelectedEpisode(ep);
      
      // Refresh list
      const eps = await listPodcastEpisodes();
      setEpisodes(eps);

      setNotification({
        type: "success",
        title: "Sinh âm thanh thành công!",
        message: `Đã khởi tạo thành công bản ghi âm Podcast kép (TTS) cho tập: ${selectedEpisode.name}`,
        detail: "Tệp âm thanh WAV đã sẵn sàng để phát trực tiếp hoặc tải về."
      });
    } catch (err) {
      console.error(err);
      const errMsg = err instanceof Error ? err.message : "Lỗi khi sinh âm thanh podcast.";
      setNotification({
        type: "error",
        title: "Sinh âm thanh thất bại",
        message: "Không thể khởi tạo âm thanh Podcast bằng Gemini TTS.",
        detail: errMsg
      });
    } finally {
      setGeneratingAudio(false);
    }
  };

  // Helper to color speaker names
  const getSpeakerColorClass = (speaker: string, index: number) => {
    const hash = speaker.split("").reduce((acc, char) => acc + char.charCodeAt(0), 0);
    const colors = [
      "border-l-4 border-indigo-500 bg-indigo-50/20 text-indigo-950",
      "border-l-4 border-emerald-500 bg-emerald-50/20 text-emerald-950",
      "border-l-4 border-amber-500 bg-amber-50/20 text-amber-950",
      "border-l-4 border-pink-500 bg-pink-50/20 text-pink-950"
    ];
    return colors[hash % colors.length];
  };

  return (
    <div className="max-w-6xl space-y-6">
      {/* Top Header */}
      <div className="flex items-center justify-between">
        <Link
          href="/studio"
          className="inline-flex items-center gap-1.5 px-3 py-1.5 border border-line hover:bg-gray-150 rounded-lg text-xs font-semibold text-muted transition-all"
        >
          <ArrowLeft className="h-4 w-4" />
          Quay lại Studio
        </Link>
        <div className="flex items-center gap-2 text-xs font-semibold text-accent bg-accent-soft/20 px-3 py-1.5 rounded-lg border border-accent/20">
          <Radio className="h-4 w-4 animate-pulse" />
          Audio Learning Mode (Podcast)
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Left Form: Creator Settings */}
        <div className="lg:col-span-1 space-y-6">
          <div className="border border-line rounded-lg bg-panel p-5 shadow-sm space-y-4">
            <h3 className="text-sm font-bold text-ink flex items-center gap-1.5 border-b border-line/60 pb-3">
              <Sparkles className="h-4.5 w-4.5 text-accent" />
              Thiết lập Podcast
            </h3>

            <form onSubmit={handleCreatePodcast} className="space-y-4 text-xs">
              {/* Context Pack/Notebook Selector */}
              <div className="space-y-1.5">
                <label className="font-semibold text-ink">Chọn ngữ cảnh (Notebook/Context)</label>
                <select
                  value={selectedNotebookId}
                  onChange={(e) => setSelectedNotebookId(e.target.value)}
                  className="w-full px-3 py-2 border border-line rounded-md bg-white focus:outline-none focus:ring-1 focus:ring-accent"
                >
                  {notebooks.map((nb) => (
                    <option key={nb.id} value={nb.id}>
                      {nb.name}
                    </option>
                  ))}
                </select>
              </div>

              {/* Episode Profile Selector */}
              <div className="space-y-1.5">
                <label className="font-semibold text-ink">Chọn cấu trúc kịch bản (Episode Profile)</label>
                <select
                  value={selectedEpProfile?.name || ""}
                  onChange={(e) => handleProfileChange(e.target.value)}
                  className="w-full px-3 py-2 border border-line rounded-md bg-white focus:outline-none focus:ring-1 focus:ring-accent"
                >
                  {epProfiles.map((p) => (
                    <option key={p.id} value={p.name}>
                      {p.name === "tech_discussion" ? "Hội thảo Chuyên gia (2 người)" : p.name === "solo_expert" ? "Chuyên gia Độc thoại (1 người)" : "Bảng phân tích Kinh tế"}
                    </option>
                  ))}
                </select>
                {selectedEpProfile && (
                  <p className="text-[10px] text-muted leading-relaxed mt-1">
                    {selectedEpProfile.description} • Gồm {selectedEpProfile.num_segments} phần thảo luận.
                  </p>
                )}
              </div>

              {/* Briefing textarea */}
              <div className="space-y-1.5">
                <label className="font-semibold text-ink">Yêu cầu/Briefing cho AI</label>
                <textarea
                  value={briefing}
                  onChange={(e) => setBriefing(e.target.value)}
                  rows={5}
                  className="w-full px-3 py-2 border border-line rounded-md bg-white focus:outline-none focus:ring-1 focus:ring-accent leading-relaxed"
                  placeholder="Nhập hướng dẫn thảo luận cho AI..."
                />
              </div>

              {/* Submit */}
              <button
                type="submit"
                disabled={creating || !selectedEpProfile}
                className="w-full flex items-center justify-center gap-1.5 px-4 py-2.5 bg-accent hover:bg-accent/90 disabled:bg-accent/60 text-white rounded-md text-xs font-bold transition-all shadow"
              >
                {creating ? (
                  <Loader2 className="h-4 w-4 animate-spin" />
                ) : (
                  <Play className="h-4 w-4" />
                )}
                <span>{creating ? "Đang xử lý kịch bản..." : "Khởi tạo Podcast mới"}</span>
              </button>
            </form>
          </div>

          {/* Episode history list */}
          <div className="border border-line rounded-lg bg-panel p-5 shadow-sm space-y-3">
            <h3 className="text-xs font-bold text-ink uppercase tracking-wider">Lịch sử Podcast</h3>
            <div className="space-y-2 max-h-[200px] overflow-y-auto pr-1">
              {episodes.length === 0 ? (
                <p className="text-[11px] text-muted">Chưa có tập podcast nào được tạo.</p>
              ) : (
                episodes.map((ep) => (
                  <button
                    key={ep.id}
                    onClick={() => setSelectedEpisode(ep)}
                    className={`w-full text-left p-2.5 border rounded-lg text-xs transition-colors flex items-center justify-between gap-2 ${
                      selectedEpisode?.id === ep.id
                        ? "border-accent bg-accent-soft/10 font-medium"
                        : "border-line bg-white hover:bg-gray-50"
                    }`}
                  >
                    <div className="truncate pr-1">
                      <div className="truncate font-semibold text-ink/90">{ep.name}</div>
                      <div className="text-[10px] text-muted mt-0.5">
                        {ep.audio_file ? "🔊 Đã sinh Audio" : "📄 Chỉ có Kịch bản"}
                      </div>
                    </div>
                  </button>
                ))
              )}
            </div>
          </div>
        </div>

        {/* Right Workspace: Script Viewer & Player */}
        <div className="lg:col-span-2 space-y-6">
          <div className="border border-line rounded-lg bg-panel p-6 shadow-sm min-h-[500px] flex flex-col justify-between">
            {creating ? (
              <div className="flex flex-col items-center justify-center my-auto text-center py-12 space-y-4">
                <Loader2 className="h-10 w-10 text-accent animate-spin" />
                <div className="space-y-1.5">
                  <h3 className="font-bold text-ink text-sm">AI đang sinh nội dung kịch bản...</h3>
                  <div className="px-4 py-2 bg-accent-soft/20 text-accent rounded-full text-xs font-semibold max-w-md mx-auto">
                    {statusMessage}
                  </div>
                  <p className="text-[10px] text-muted leading-relaxed max-w-sm">
                    Tiến trình này chạy tuần tự qua các phân đoạn để đảm bảo tính liên kết kịch bản. Vui lòng giữ cửa sổ!
                  </p>
                </div>
              </div>
            ) : selectedEpisode ? (
              <div className="space-y-6 flex flex-col h-full justify-between">
                {/* Header Episode Info */}
                <div className="border-b border-line/60 pb-4 flex flex-col md:flex-row md:items-center justify-between gap-4">
                  <div className="space-y-1">
                    <h2 className="text-base font-extrabold text-ink leading-tight">{selectedEpisode.name}</h2>
                    <p className="text-[11px] text-muted">
                      Briefing: {selectedEpisode.briefing}
                    </p>
                  </div>
                  
                  {/* Audio Controls */}
                  <div className="shrink-0">
                    {selectedEpisode.audio_file ? (
                      <div className="flex flex-col gap-2">
                        <audio
                          src={getPodcastAudioUrl(selectedEpisode.id)}
                          controls
                          className="h-9 w-full md:w-60 focus:outline-none"
                        />
                      </div>
                    ) : (
                      <button
                        onClick={handleGenerateAudio}
                        disabled={generatingAudio || !selectedEpisode.transcript?.transcript?.length}
                        title={!selectedEpisode.transcript?.transcript?.length ? "Đợi kịch bản thoại hoàn tất trước khi sinh âm thanh." : undefined}
                        className="flex items-center gap-1.5 px-3 py-2 bg-indigo-600 hover:bg-indigo-700 disabled:bg-indigo-300 text-white rounded-lg text-xs font-bold transition-all shadow"
                      >
                        {generatingAudio ? (
                          <Loader2 className="h-4 w-4 animate-spin" />
                        ) : (
                          <Volume2 className="h-4 w-4" />
                        )}
                        <span>{generatingAudio ? "Đang sinh Audio..." : selectedEpisode.transcript?.transcript?.length ? "Sinh âm thanh (TTS)" : "Đợi kịch bản thoại"}</span>
                      </button>
                    )}
                  </div>
                </div>

                {/* Main Script Dialogue */}
                <div className="space-y-4 max-h-[500px] overflow-y-auto pr-2 my-4">
                  {selectedEpisode.content?.startsWith("Lỗi sinh nội dung") ? (
                    <div className="flex flex-col items-center justify-center text-center py-12 text-muted">
                      <AlertCircle className="h-8 w-8 text-warn mb-2" />
                      <p className="font-semibold text-ink">Không thể tạo kịch bản podcast.</p>
                      <p className="mt-1 max-w-md text-xs leading-relaxed">{selectedEpisode.content}</p>
                    </div>
                  ) : selectedEpisode.transcript?.transcript && selectedEpisode.transcript.transcript.length > 0 ? (
                    selectedEpisode.transcript.transcript.map((entry: DialogueEntry, idx: number) => (
                      <div
                        key={idx}
                        className={`p-4 rounded-r-xl rounded-l-xs border border-line/50 shadow-2xs space-y-2 transition-all ${getSpeakerColorClass(
                          entry.speaker,
                          idx
                        )}`}
                      >
                        <div className="font-bold text-xs flex items-center gap-1.5 opacity-90 font-sans">
                          <User className="h-3.5 w-3.5" />
                          <span>{entry.speaker}</span>
                        </div>
                        <p className="m-0 font-serif text-[14.5px] leading-relaxed text-ink/95">
                          {entry.dialogue}
                        </p>
                      </div>
                    ))
                  ) : selectedEpisode.outline?.segments && selectedEpisode.outline.segments.length > 0 ? (
                    <div className="space-y-3">
                      <div className="flex items-center gap-1 text-accent font-bold text-xs uppercase tracking-wider border-b border-line/40 pb-2">
                        <FileText className="h-4 w-4" /> Outline tóm tắt (Kịch bản thoại đang sinh...)
                      </div>
                      {selectedEpisode.outline.segments.map((seg, idx) => (
                        <div key={idx} className="bg-gray-50 border border-line/60 rounded-lg p-3 space-y-1">
                          <div className="font-bold text-ink text-xs">Phần {idx+1}: {seg.name}</div>
                          <div className="text-[11px] text-muted leading-relaxed">{seg.description}</div>
                        </div>
                      ))}
                    </div>
                  ) : (
                    <div className="flex flex-col items-center justify-center text-center py-12 text-muted">
                      <AlertCircle className="h-8 w-8 text-warn mb-2" />
                      <p>Kịch bản đang được chuẩn bị. Vui lòng làm mới trang.</p>
                    </div>
                  )}
                </div>

                {/* Footer Traceability info */}
                <div className="pt-4 border-t border-line/60 flex flex-wrap gap-4 items-center text-[10px] text-muted font-semibold uppercase tracking-wider">
                  <div>
                    Mô hình Outline: <span className="text-ink font-bold">{selectedEpisode.episode_profile?.name || "Mặc định"}</span>
                  </div>
                  <div>
                    Giọng nói: <span className="text-ink font-bold">{selectedEpisode.speaker_profile?.name || "Mặc định"}</span>
                  </div>
                  <div>
                    Bảo mật: <span className="text-accent font-bold">Local-First</span>
                  </div>
                </div>
              </div>
            ) : (
              <div className="flex flex-col items-center justify-center my-auto text-center py-12 text-muted">
                <FileAudio className="h-12 w-12 text-accent/30 mb-3" />
                <h3 className="font-bold text-ink text-sm">Chưa chọn tập Podcast</h3>
                <p className="text-[11px] max-w-xs leading-relaxed mt-1">
                  Chọn một tập podcast từ lịch sử ở góc trái hoặc thiết lập và bấm để khởi tạo một kịch bản thoại mới.
                </p>
              </div>
            )}
          </div>
        </div>
      </div>

      {/* 2-Template Synchronous Popup Notification Modal (Thành công & Thất bại) */}
      {notification && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 backdrop-blur-sm p-4">
          <div className="w-full max-w-md bg-panel border border-line rounded-xl shadow-2xl p-6 space-y-4">
            <div className="flex items-start gap-3">
              {notification.type === "success" ? (
                <div className="p-2.5 bg-emerald-100 text-emerald-600 rounded-full shrink-0">
                  <CheckCircle className="h-6 w-6" />
                </div>
              ) : (
                <div className="p-2.5 bg-red-100 text-red-600 rounded-full shrink-0">
                  <AlertCircle className="h-6 w-6" />
                </div>
              )}
              <div className="space-y-1">
                <h3 className={`text-sm font-bold ${notification.type === "success" ? "text-emerald-950" : "text-red-950"}`}>
                  {notification.title}
                </h3>
                <p className="text-xs text-ink/90 font-medium leading-relaxed">
                  {notification.message}
                </p>
                {notification.detail && (
                  <p className="text-[11px] text-muted font-mono bg-gray-50 border border-line/60 p-2 rounded mt-2 break-all">
                    {notification.detail}
                  </p>
                )}
              </div>
            </div>

            <div className="flex justify-end pt-2">
              <button
                onClick={() => setNotification(null)}
                className={`px-4 py-1.5 rounded-md text-xs font-semibold transition-all ${
                  notification.type === "success"
                    ? "bg-emerald-600 hover:bg-emerald-700 text-white shadow-sm"
                    : "bg-red-600 hover:bg-red-700 text-white shadow-sm"
                }`}
              >
                Đóng
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
