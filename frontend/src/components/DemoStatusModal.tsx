import React from 'react';
import { Info, Play, ArrowRight, ArrowLeft } from 'lucide-react';
import AccessibleModal from './AccessibleModal';

interface DemoStatusModalProps {
  isOpen: boolean;
  onClose: () => void;
  onOpenSample: () => void;
  onViewWorkflow: () => void;
  practiceModeEnabled?: boolean;
  onOpenPractice?: () => void;
  fallbackFocusRef?: React.RefObject<HTMLElement | null>;
}

const DemoStatusModal: React.FC<DemoStatusModalProps> = ({
  isOpen,
  onClose,
  onOpenSample,
  onViewWorkflow,
  practiceModeEnabled = false,
  onOpenPractice,
  fallbackFocusRef,
}) => {
  return (
    <AccessibleModal
      isOpen={isOpen}
      onClose={onClose}
      labelledBy="demo-status-title"
      fallbackFocusRef={fallbackFocusRef}
      maxWidthClass="max-w-xl"
    >
      <div className="pr-10">
        <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-white/10 border border-white/15 text-gray-200 text-xs font-bold uppercase tracking-wider mb-3">
          <Info className="w-3.5 h-3.5 text-blue-400" />
          Frontend Showcase Mode
        </div>
        <h2 id="demo-status-title" className="text-2xl font-black tracking-tight text-white mb-3">
          About Demo Mode &amp; Local Practice
        </h2>
        <p className="text-sm sm:text-base text-gray-300 leading-relaxed mb-4">
          {practiceModeEnabled
            ? 'Local practice mode is enabled for this browser session. You can upload a text-based PDF resume or use the synthetic two-page PDF to review pages with your local FastAPI and PostgreSQL stack.'
            : 'This public site is running in standalone frontend showcase mode. Account signup, live demo booking, resume uploads, and backend AI interviews are disabled here.'}
        </p>
        <p className="text-sm text-gray-400 leading-relaxed mb-6">
          No personal details or bookings are collected here. You can explore the clearly labeled synthetic sample or inspect the automated screening workflow below.
        </p>
      </div>

      <div className="flex flex-col sm:flex-row flex-wrap gap-3 pt-4 border-t border-white/10">
        {practiceModeEnabled && onOpenPractice && (
          <button
            type="button"
            onClick={onOpenPractice}
            className="inline-flex items-center justify-center gap-2 px-5 py-2.5 rounded-full bg-blue-600 text-white hover:bg-blue-500 text-sm font-bold transition-colors"
          >
            Upload my resume
          </button>
        )}
        <button
          type="button"
          onClick={onOpenSample}
          className="inline-flex items-center justify-center gap-2 px-5 py-2.5 rounded-full bg-white text-black hover:bg-gray-200 text-sm font-black transition-colors"
        >
          <Play className="w-4 h-4 fill-current" />
          Try a sample
        </button>
        <button
          type="button"
          onClick={onViewWorkflow}
          className="inline-flex items-center justify-center gap-2 px-5 py-2.5 rounded-full border border-white/20 bg-white/5 hover:bg-white/10 text-white text-sm font-bold transition-colors"
        >
          See How It Works
          <ArrowRight className="w-4 h-4" />
        </button>
        <button
          type="button"
          onClick={onClose}
          className="inline-flex items-center justify-center gap-2 px-5 py-2.5 rounded-full border border-white/10 text-gray-300 hover:text-white hover:border-white/25 text-sm font-semibold transition-colors sm:ml-auto"
        >
          <ArrowLeft className="w-4 h-4" />
          Back to showcase
        </button>
      </div>
    </AccessibleModal>
  );
};

export default DemoStatusModal;
