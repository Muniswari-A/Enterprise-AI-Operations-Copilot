import React, { useState, useEffect } from 'react';
import { useAuth } from '../context/AuthContext';
import { drafterApi } from '../api/drafter';
import { hrApi } from '../api/hr';
import { EmailDraftGenerateRequest, EmailDraftGenerateResponse, LeaveRequest } from '../types';
import { formatApiError } from '../api/client';
import {
  Mail,
  Sparkles,
  Copy,
  Check,
  AlertCircle,
  FileText,
  ShieldCheck,
  Info,
  Calendar,
  SendHorizontal,
  Bot,
} from 'lucide-react';

export const EmailDrafterPage: React.FC = () => {
  const { user, hasRole } = useAuth();
  const isManager = hasRole(['MANAGER', 'HR_ADMIN', 'SUPER_ADMIN']);
  const isHrAdmin = hasRole(['HR_ADMIN', 'SUPER_ADMIN']);

  // Request State
  const [draftType, setDraftType] = useState<EmailDraftGenerateRequest['draft_type']>('LEAVE_REQUEST');
  const [leaveRequestId, setLeaveRequestId] = useState<string>('');
  const [policyCode, setPolicyCode] = useState<string>('POL-LEAVE-01');
  const [announcementTopic, setAnnouncementTopic] = useState<string>('');
  const [recipientEmail, setRecipientEmail] = useState<string>('');
  const [additionalContext, setAdditionalContext] = useState<string>('');

  // Context Data
  const [myLeaves, setMyLeaves] = useState<LeaveRequest[]>([]);
  const [pendingTeamLeaves, setPendingTeamLeaves] = useState<LeaveRequest[]>([]);

  // Generation & Output State
  const [isLoading, setIsLoading] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);
  const [draftResponse, setDraftResponse] = useState<EmailDraftGenerateResponse | null>(null);

  // Editable Output Fields
  const [editableSubject, setEditableSubject] = useState<string>('');
  const [editableBody, setEditableBody] = useState<string>('');
  const [editableRecipient, setEditableRecipient] = useState<string>('');
  const [copied, setCopied] = useState<boolean>(false);

  // Load relevant leave requests for grounding selector
  useEffect(() => {
    hrApi
      .getMyLeaveRequests(10)
      .then((data) => {
        setMyLeaves(data);
        if (data.length > 0 && !leaveRequestId) {
          setLeaveRequestId(String(data[0].id));
        }
      })
      .catch(() => {});

    if (isManager) {
      hrApi
        .listLeaveRequests({ status: 'PENDING' })
        .then((data: LeaveRequest[]) => setPendingTeamLeaves(data))
        .catch(() => {});
    }
  }, [isManager]);

  const handleGenerate = async (e: React.FormEvent) => {
    e.preventDefault();
    setIsLoading(true);
    setError(null);
    setCopied(false);

    try {
      const payload: EmailDraftGenerateRequest = {
        draft_type: draftType,
        leave_request_id: leaveRequestId ? parseInt(leaveRequestId, 10) : undefined,
        policy_code: draftType === 'HR_ANNOUNCEMENT' ? policyCode : undefined,
        announcement_topic: draftType === 'HR_ANNOUNCEMENT' ? announcementTopic : undefined,
        recipient_email: recipientEmail || undefined,
        additional_context: additionalContext || undefined,
      };

      const res = await drafterApi.generateEmailDraft(payload);
      setDraftResponse(res);
      setEditableSubject(res.subject);
      setEditableBody(res.body);
      setEditableRecipient(res.recipient_to);
    } catch (err) {
      setError(formatApiError(err));
    } finally {
      setIsLoading(false);
    }
  };

  const handleCopy = () => {
    const fullText = `To: ${editableRecipient}\nSubject: ${editableSubject}\n\n${editableBody}`;
    navigator.clipboard.writeText(fullText);
    setCopied(true);
    setTimeout(() => setCopied(false), 2500);
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="border-b border-slate-200/80 pb-5">
        <div className="flex items-center space-x-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-indigo-600 text-white shadow-sm">
            <Mail className="h-5 w-5" />
          </div>
          <div>
            <h1 className="text-2xl font-bold tracking-tight text-slate-900">
              Generative Email Drafter
            </h1>
            <p className="mt-0.5 text-xs text-slate-500">
              AI-assisted corporate communications grounded strictly in verified employee records and HR policies.
            </p>
          </div>
        </div>
      </div>

      {/* Safety Notice Banner */}
      <div className="rounded-xl border border-blue-200 bg-blue-50/70 p-4 text-xs text-blue-800 flex items-start space-x-3">
        <ShieldCheck className="h-5 w-5 text-blue-600 flex-shrink-0 mt-0.5" />
        <div>
          <span className="font-bold text-blue-900">Strict Human-in-the-Loop Safeguard:</span>
          <p className="mt-0.5 text-blue-700">
            This tool generates <strong>editable drafts only</strong>. For enterprise audit compliance, emails are <strong>never</strong> dispatched automatically. You can review, modify, and copy the draft to dispatch through your preferred email client or portal workflow.
          </p>
        </div>
      </div>

      {/* Error Banner */}
      {error && (
        <div className="rounded-xl border border-red-200 bg-red-50 p-4 text-xs text-red-700 flex items-center space-x-3">
          <AlertCircle className="h-5 w-5 text-red-500 flex-shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {/* Main Grid: Form Left, Output Right */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
        {/* Left Column: Drafter Controls */}
        <div className="lg:col-span-5 rounded-2xl border border-slate-200/80 bg-white p-5 shadow-sm">
          <form onSubmit={handleGenerate} className="space-y-4">
            <h2 className="text-xs font-bold uppercase tracking-wider text-slate-500 flex items-center space-x-2">
              <Sparkles className="h-4 w-4 text-indigo-500" />
              <span>Draft Configuration</span>
            </h2>

            {/* Draft Type Selection */}
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1.5">
                Communication Type
              </label>
              <select
                value={draftType}
                onChange={(e) => {
                  setDraftType(e.target.value as any);
                  setError(null);
                }}
                className="w-full rounded-xl border border-slate-200 bg-slate-50/50 px-3 py-2 text-xs text-slate-800 focus:border-indigo-500 focus:bg-white focus:outline-none"
              >
                <option value="LEAVE_REQUEST">Leave Request (Employee Application)</option>
                {isManager && (
                  <>
                    <option value="APPROVAL_NOTIFICATION">Approval Notification (Manager Decision)</option>
                    <option value="REJECTION_NOTIFICATION">Rejection Notification (Manager Decision)</option>
                  </>
                )}
                {isHrAdmin && (
                  <option value="HR_ANNOUNCEMENT">HR Corporate Announcement / Policy Update</option>
                )}
              </select>
            </div>

            {/* Leave Request Grounding Selector */}
            {draftType === 'LEAVE_REQUEST' && (
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1.5">
                  Select Associated Leave Application
                </label>
                <select
                  value={leaveRequestId}
                  onChange={(e) => setLeaveRequestId(e.target.value)}
                  className="w-full rounded-xl border border-slate-200 bg-slate-50/50 px-3 py-2 text-xs text-slate-800 focus:border-indigo-500 focus:bg-white focus:outline-none"
                >
                  <option value="">-- Generic / Manual Request --</option>
                  {myLeaves.map((l) => (
                    <option key={l.id} value={l.id}>
                      #{l.id} - {l.leave_type?.name || 'Leave'} ({l.start_date} to {l.end_date}, {l.days_count}d)
                    </option>
                  ))}
                </select>
              </div>
            )}

            {/* Manager Approvals Grounding Selector */}
            {(draftType === 'APPROVAL_NOTIFICATION' || draftType === 'REJECTION_NOTIFICATION') && (
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1.5">
                  Select Team Leave Request to Action
                </label>
                <select
                  value={leaveRequestId}
                  onChange={(e) => setLeaveRequestId(e.target.value)}
                  className="w-full rounded-xl border border-slate-200 bg-slate-50/50 px-3 py-2 text-xs text-slate-800 focus:border-indigo-500 focus:bg-white focus:outline-none"
                >
                  <option value="">-- Select Pending Request --</option>
                  {pendingTeamLeaves.map((l) => (
                    <option key={l.id} value={l.id}>
                      #{l.id} - {l.employee?.full_name || `Employee #${l.employee_id}`} ({l.leave_type?.name}, {l.days_count}d)
                    </option>
                  ))}
                </select>
              </div>
            )}

            {/* HR Announcement Policy Code & Topic */}
            {draftType === 'HR_ANNOUNCEMENT' && (
              <>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1.5">
                    Policy Code Reference
                  </label>
                  <input
                    type="text"
                    value={policyCode}
                    onChange={(e) => setPolicyCode(e.target.value)}
                    placeholder="e.g. POL-LEAVE-01"
                    className="w-full rounded-xl border border-slate-200 bg-slate-50/50 px-3 py-2 text-xs text-slate-800 focus:border-indigo-500 focus:bg-white focus:outline-none font-mono"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1.5">
                    Announcement Topic
                  </label>
                  <input
                    type="text"
                    value={announcementTopic}
                    onChange={(e) => setAnnouncementTopic(e.target.value)}
                    placeholder="e.g. Annual Leave Carryover Deadline"
                    className="w-full rounded-xl border border-slate-200 bg-slate-50/50 px-3 py-2 text-xs text-slate-800 focus:border-indigo-500 focus:bg-white focus:outline-none"
                  />
                </div>
              </>
            )}

            {/* Recipient Email Override */}
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1.5">
                Target Recipient Email (Optional)
              </label>
              <input
                type="email"
                value={recipientEmail}
                onChange={(e) => setRecipientEmail(e.target.value)}
                placeholder="Auto-derived from database if left empty"
                className="w-full rounded-xl border border-slate-200 bg-slate-50/50 px-3 py-2 text-xs text-slate-800 focus:border-indigo-500 focus:bg-white focus:outline-none"
              />
            </div>

            {/* Additional Guidance / Tone */}
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1.5">
                Additional Notes / Tone Guidance
              </label>
              <textarea
                value={additionalContext}
                onChange={(e) => setAdditionalContext(e.target.value)}
                rows={3}
                placeholder="e.g. 'Emphasize handover of critical sprint tickets', or 'Kindly express urgency'."
                className="w-full rounded-xl border border-slate-200 bg-slate-50/50 p-3 text-xs text-slate-800 focus:border-indigo-500 focus:bg-white focus:outline-none"
              />
            </div>

            <button
              type="submit"
              disabled={isLoading}
              className="w-full inline-flex items-center justify-center space-x-2 rounded-xl bg-indigo-600 px-4 py-2.5 text-xs font-bold text-white shadow-sm hover:bg-indigo-700 transition-colors disabled:opacity-50"
            >
              <Sparkles className={`h-4 w-4 ${isLoading ? 'animate-spin' : ''}`} />
              <span>{isLoading ? 'Synthesizing Verified Draft...' : 'Generate AI Draft'}</span>
            </button>
          </form>
        </div>

        {/* Right Column: Generated Editable Draft */}
        <div className="lg:col-span-7 space-y-4">
          {draftResponse ? (
            <div className="rounded-2xl border border-slate-200/80 bg-white p-5 shadow-sm space-y-4 animate-in fade-in duration-200">
              {/* Draft Status Header */}
              <div className="flex flex-wrap items-center justify-between gap-2 pb-3 border-b border-slate-100">
                <div className="flex items-center space-x-2">
                  <span className="inline-flex items-center rounded-full bg-emerald-50 border border-emerald-200 px-2.5 py-0.5 text-[10px] font-bold text-emerald-700">
                    AI DRAFT READY
                  </span>
                  <span
                    className={`rounded-full px-2 py-0.5 text-[10px] font-semibold ${
                      draftResponse.is_mock
                        ? 'bg-amber-100 text-amber-800'
                        : 'bg-indigo-100 text-indigo-800'
                    }`}
                  >
                    {draftResponse.is_mock ? 'Mock Mode' : draftResponse.model}
                  </span>
                </div>

                <button
                  onClick={handleCopy}
                  className="inline-flex items-center space-x-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50 shadow-sm transition-colors"
                >
                  {copied ? (
                    <>
                      <Check className="h-3.5 w-3.5 text-emerald-600" />
                      <span className="text-emerald-700 font-bold">Copied!</span>
                    </>
                  ) : (
                    <>
                      <Copy className="h-3.5 w-3.5 text-slate-500" />
                      <span>Copy Full Draft</span>
                    </>
                  )}
                </button>
              </div>

              {/* Editable Recipient */}
              <div>
                <label className="block text-[11px] font-semibold text-slate-500 uppercase tracking-wider mb-1">
                  Recipient (To)
                </label>
                <input
                  type="text"
                  value={editableRecipient}
                  onChange={(e) => setEditableRecipient(e.target.value)}
                  className="w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs text-slate-800 font-medium focus:border-indigo-500 focus:outline-none"
                />
              </div>

              {/* Editable Subject */}
              <div>
                <label className="block text-[11px] font-semibold text-slate-500 uppercase tracking-wider mb-1">
                  Subject Line
                </label>
                <input
                  type="text"
                  value={editableSubject}
                  onChange={(e) => setEditableSubject(e.target.value)}
                  className="w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs font-bold text-slate-900 focus:border-indigo-500 focus:outline-none"
                />
              </div>

              {/* Editable Body */}
              <div>
                <label className="block text-[11px] font-semibold text-slate-500 uppercase tracking-wider mb-1">
                  Email Body (Editable)
                </label>
                <textarea
                  value={editableBody}
                  onChange={(e) => setEditableBody(e.target.value)}
                  rows={10}
                  className="w-full rounded-xl border border-slate-200 bg-white p-3.5 text-xs text-slate-800 leading-relaxed font-sans focus:border-indigo-500 focus:outline-none"
                />
              </div>

              {/* Grounded Facts Disclosure Drawer */}
              {Object.keys(draftResponse.grounded_facts).length > 0 && (
                <div className="rounded-xl border border-slate-100 bg-slate-50/70 p-3.5 text-xs text-slate-600 space-y-1.5">
                  <span className="font-bold text-slate-700 flex items-center space-x-1.5">
                    <ShieldCheck className="h-3.5 w-3.5 text-indigo-600" />
                    <span>Verified Database Grounding Facts</span>
                  </span>
                  <div className="grid grid-cols-2 gap-x-4 gap-y-1 text-[11px] text-slate-500 pt-1">
                    {Object.entries(draftResponse.grounded_facts).map(([key, val]) => (
                      <div key={key}>
                        <span className="font-semibold text-slate-700">{key}:</span> {String(val)}
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          ) : (
            <div className="rounded-2xl border border-dashed border-slate-300 bg-slate-50/50 p-12 text-center text-slate-400">
              <Mail className="h-8 w-8 mx-auto text-slate-300 mb-2" />
              <p className="text-xs font-semibold text-slate-600">No Draft Generated Yet</p>
              <p className="text-[11px] text-slate-400 mt-1 max-w-sm mx-auto">
                Configure your communication type on the left and click "Generate AI Draft" to synthesize a grounded, editable email.
              </p>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
