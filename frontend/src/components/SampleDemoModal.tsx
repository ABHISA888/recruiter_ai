import React, { useEffect, useState } from 'react';
import {
  RotateCcw,
  ArrowLeft,
  Home,
  FileText,
  Code2,
  Cpu,
  GraduationCap,
  Star,
  CheckCircle2,
  Sparkles,
} from 'lucide-react';
import { useReducedMotion } from 'framer-motion';
import AccessibleModal from './AccessibleModal';

interface SampleDemoModalProps {
  isOpen: boolean;
  onClose: () => void;
  onReturnHome: () => void;
  fallbackFocusRef?: React.RefObject<HTMLElement | null>;
}

const EXTRACTED_CHIPS = [
  { label: 'Skill: React', icon: Code2, tone: 'text-green-400 bg-green-500/10 border-green-500/30' },
  { label: 'Exp: 5 Years', icon: Cpu, tone: 'text-blue-400 bg-blue-500/10 border-blue-500/30' },
  { label: 'Education: Masters', icon: GraduationCap, tone: 'text-purple-400 bg-purple-500/10 border-purple-500/30' },
  { label: 'Status: Top 10%', icon: Star, tone: 'text-yellow-400 bg-yellow-500/10 border-yellow-500/30' },
];

const SampleDemoModal: React.FC<SampleDemoModalProps> = ({
  isOpen,
  onClose,
  onReturnHome,
  fallbackFocusRef,
}) => {
  const shouldReduceMotion = useReducedMotion();
  const [stage, setStage] = useState<1 | 2 | 3>(1);
  const [replayNonce, setReplayNonce] = useState(0);

  useEffect(() => {
    if (!isOpen) return;
    if (shouldReduceMotion) {
      setStage(3);
      return;
    }
    setStage(1);
    const t1 = setTimeout(() => setStage(2), 700);
    const t2 = setTimeout(() => setStage(3), 1500);
    return () => {
      clearTimeout(t1);
      clearTimeout(t2);
    };
  }, [isOpen, replayNonce, shouldReduceMotion]);

  const handleReplay = () => {
    setReplayNonce((n) => n + 1);
  };

  return (
    <AccessibleModal
      isOpen={isOpen}
      onClose={onClose}
      labelledBy="sample-demo-title"
      fallbackFocusRef={fallbackFocusRef}
      maxWidthClass="max-w-4xl"
    >
      <div className="pr-10">
        <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-blue-500/15 border border-blue-400/30 text-blue-300 text-xs font-bold uppercase tracking-wider mb-3">
          <Sparkles className="w-3.5 h-3.5" />
          Synthetic Sample • Simulated Preview (No Backend or API Key)
        </div>
        <h2 id="sample-demo-title" className="text-2xl sm:text-3xl font-black tracking-tight text-white mb-2">
          Interactive Screening Sample
        </h2>
        <p className="text-sm sm:text-base text-gray-400 mb-6">
          This walkthrough replays a pre-scripted Senior Frontend Engineer candidate sample using the RecruiterAI parser and screening visuals. Live resume upload and local LLM sessions will connect here in upcoming milestones.
        </p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-5 mb-6">
        {/* Parser Visual */}
        <div className="rounded-2xl border border-white/10 bg-white/[0.03] p-5 flex flex-col justify-between">
          <div>
            <div className="flex items-center justify-between gap-2 mb-4">
              <div className="flex items-center gap-2.5">
                <div className="w-9 h-9 rounded-xl bg-blue-500/15 border border-blue-500/30 flex items-center justify-center">
                  <FileText className="w-5 h-5 text-blue-400" />
                </div>
                <div>
                  <p className="text-sm font-bold text-white">Holographic Resume Parser</p>
                  <p className="text-xs text-gray-400">
                    {stage === 1 ? 'Scanning sample_candidate_cv.pdf...' : '4 structured signals extracted'}
                  </p>
                </div>
              </div>
              <span className="text-[11px] font-mono px-2.5 py-1 rounded-full bg-white/5 border border-white/10 text-gray-300">
                Sample PDF
              </span>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
              {EXTRACTED_CHIPS.map((chip) => {
                const Icon = chip.icon;
                const visible = stage >= 2;
                return (
                  <div
                    key={chip.label}
                    className={`px-3.5 py-2.5 rounded-xl border flex items-center gap-2.5 transition-opacity duration-300 ${chip.tone} ${
                      visible ? 'opacity-100' : 'opacity-25'
                    }`}
                  >
                    <Icon className="w-4 h-4 shrink-0" />
                    <span className="text-xs font-bold">{chip.label}</span>
                  </div>
                );
              })}
            </div>
          </div>

          <div className="mt-4 pt-3 border-t border-white/10 text-xs text-gray-400 flex items-center justify-between">
            <span>Role match: Senior Frontend</span>
            <span className="text-blue-300 font-semibold">Step {stage >= 2 ? '2/2' : '1/2'}</span>
          </div>
        </div>

        {/* AI Screening Chat Visual */}
        <div className="rounded-2xl border border-white/10 bg-white/[0.03] p-5 flex flex-col justify-between">
          <div>
            <div className="flex items-center justify-between gap-2 mb-4 pb-3 border-b border-white/10">
              <div>
                <p className="text-sm font-bold text-white">AI Interview Agent</p>
                <p className="text-xs text-green-400">● Synthetic Screening Replay</p>
              </div>
              <span className="text-[11px] font-bold px-2.5 py-1 rounded-full bg-purple-500/15 border border-purple-400/30 text-purple-300">
                Scripted
              </span>
            </div>

            <div className="space-y-3">
              <div className="bg-[#B197FC]/20 border border-[#B197FC]/30 p-3.5 rounded-2xl rounded-tl-none text-xs sm:text-sm text-gray-200 leading-relaxed">
                Hi! I noticed you have 5 years of React experience. Can you tell me about a challenge you solved recently?
              </div>

              {stage >= 2 ? (
                <div className="bg-white/10 border border-white/20 p-3.5 rounded-2xl rounded-tr-none text-xs sm:text-sm text-gray-200 leading-relaxed ml-4">
                  At my last role, I optimized rendering for a complex dashboard, reducing TTFB by 40% using memoization and custom hooks.
                </div>
              ) : (
                <div className="bg-white/5 border border-white/10 p-3 rounded-xl text-xs text-gray-400 ml-4">
                  Preparing synthetic candidate response...
                </div>
              )}

              {stage >= 3 && (
                <div className="inline-flex items-center gap-2 bg-green-500/15 border border-green-500/30 px-3.5 py-1.5 rounded-full text-xs font-bold text-green-400">
                  <CheckCircle2 className="w-4 h-4" />
                  Strong Match (92%) • Shortlisted (Sample)
                </div>
              )}
            </div>
          </div>
        </div>
      </div>

      {/* Controls */}
      <div className="flex flex-col sm:flex-row flex-wrap items-stretch sm:items-center justify-between gap-3 pt-4 border-t border-white/10">
        <div className="flex flex-col sm:flex-row gap-3">
          <button
            type="button"
            onClick={handleReplay}
            className="inline-flex items-center justify-center gap-2 px-5 py-2.5 rounded-full bg-blue-600 hover:bg-blue-500 text-white text-sm font-bold transition-colors"
          >
            <RotateCcw className="w-4 h-4" />
            Replay sample
          </button>
          <button
            type="button"
            onClick={onClose}
            className="inline-flex items-center justify-center gap-2 px-5 py-2.5 rounded-full border border-white/20 bg-white/5 hover:bg-white/10 text-white text-sm font-bold transition-colors"
          >
            <ArrowLeft className="w-4 h-4" />
            Back to showcase
          </button>
        </div>

        <button
          type="button"
          onClick={onReturnHome}
          className="inline-flex items-center justify-center gap-2 px-5 py-2.5 rounded-full border border-white/10 text-gray-300 hover:text-white hover:border-white/25 text-sm font-semibold transition-colors"
        >
          <Home className="w-4 h-4" />
          Return home
        </button>
      </div>
    </AccessibleModal>
  );
};

export default SampleDemoModal;
