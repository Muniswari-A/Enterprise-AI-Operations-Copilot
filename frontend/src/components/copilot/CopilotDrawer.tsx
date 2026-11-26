import React, { useState, useEffect, useRef } from 'react';
import {
  Sparkles,
  X,
  Send,
  RotateCcw,
  Bot,
  User as UserIcon,
  Loader2,
  FileText,
  Clock,
  Calendar,
  AlertCircle,
  HelpCircle,
  ChevronDown,
  ChevronUp,
} from 'lucide-react';
import { copilotApi, ChatMessage, ToolExecutionResult, AIHealthStatus } from '../../api/copilot';
import { PolicyCitation } from '../../types';
import { formatApiError } from '../../api/client';

export const CopilotDrawer: React.FC = () => {
  const [isOpen, setIsOpen] = useState<boolean>(false);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [inputQuery, setInputQuery] = useState<string>('');
  const [isLoading, setIsLoading] = useState<boolean>(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [healthStatus, setHealthStatus] = useState<AIHealthStatus | null>(null);
  const [toolsHistory, setToolsHistory] = useState<Record<number, ToolExecutionResult[]>>({});
  const [citationsHistory, setCitationsHistory] = useState<Record<number, PolicyCitation[]>>({});
  const [expandedCitationIndex, setExpandedCitationIndex] = useState<number | null>(null);

  const messagesEndRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);

  // Fetch AI health status on mount
  useEffect(() => {
    const fetchHealth = async () => {
      try {
        const health = await copilotApi.getHealth();
        setHealthStatus(health);
      } catch {
        // Non-blocking
      }
    };
    fetchHealth();
  }, []);

  // Auto-scroll to bottom of chat
  useEffect(() => {
    if (isOpen) {
      messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
      inputRef.current?.focus();
    }
  }, [messages, isOpen, isLoading]);

  const handleSend = async (textToSend?: string) => {
    const query = (textToSend || inputQuery).trim();
    if (!query || isLoading) return;

    setErrorMessage(null);
    setInputQuery('');

    const newMessages: ChatMessage[] = [
      ...messages,
      { role: 'user', content: query, timestamp: new Date().toISOString() },
    ];
    setMessages(newMessages);
    setIsLoading(true);

    try {
      const res = await copilotApi.chat(newMessages);
      const assistantMsgIndex = newMessages.length;

      setMessages([
        ...newMessages,
        { role: 'assistant', content: res.message, timestamp: new Date().toISOString() },
      ]);

      if (res.tools_executed && res.tools_executed.length > 0) {
        setToolsHistory((prev) => ({ ...prev, [assistantMsgIndex]: res.tools_executed }));
      }
      if (res.citations && res.citations.length > 0) {
        setCitationsHistory((prev) => ({ ...prev, [assistantMsgIndex]: res.citations }));
      }
    } catch (err) {
      setErrorMessage(formatApiError(err));
    } finally {
      setIsLoading(false);
    }
  };

  const handleClear = async () => {
    try {
      await copilotApi.clearSession();
      setMessages([]);
      setToolsHistory({});
      setCitationsHistory({});
      setErrorMessage(null);
    } catch (err) {
      setErrorMessage(formatApiError(err));
    }
  };

  const quickPrompts = [
    'What is my annual leave balance?',
    'Show my recent attendance records',
    'Do I have any pending team approvals?',
    'What are the company remote work rules?',
  ];

  return (
    <>
      {/* Floating Action Button */}
      {!isOpen && (
        <button
          onClick={() => setIsOpen(true)}
          className="fixed bottom-6 right-6 z-40 flex items-center space-x-2.5 rounded-full bg-slate-900 px-4 py-3 text-white shadow-xl hover:bg-slate-800 hover:shadow-2xl hover:scale-105 transition-all duration-200 border border-slate-700/80 group"
          title="Open AI Operations Copilot"
        >
          <div className="flex h-7 w-7 items-center justify-center rounded-full bg-indigo-500/20 text-indigo-400 group-hover:bg-indigo-500/30">
            <Sparkles className="h-4 w-4 text-indigo-400 animate-pulse" />
          </div>
          <span className="text-xs font-semibold tracking-wide">AI Copilot</span>
          {healthStatus && (
            <span
              className={`rounded-full px-2 py-0.5 text-[10px] font-bold ${
                healthStatus.is_mock
                  ? 'bg-amber-500/20 text-amber-300'
                  : 'bg-emerald-500/20 text-emerald-300'
              }`}
            >
              {healthStatus.is_mock ? 'Mock' : healthStatus.model}
            </span>
          )}
        </button>
      )}

      {/* Floating Copilot Chat Drawer / Window */}
      {isOpen && (
        <div className="fixed bottom-6 right-6 z-50 flex flex-col w-[92vw] sm:w-[420px] h-[580px] max-h-[85vh] rounded-2xl bg-white shadow-2xl border border-slate-200 overflow-hidden animate-in fade-in slide-in-from-bottom-4 duration-200">
          {/* Header */}
          <div className="flex items-center justify-between border-b border-slate-200/80 bg-slate-900 px-4 py-3.5 text-white">
            <div className="flex items-center space-x-2.5">
              <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-indigo-600 text-white">
                <Bot className="h-4 w-4" />
              </div>
              <div>
                <h3 className="text-xs font-bold tracking-tight text-white flex items-center gap-1.5">
                  Operations Copilot
                  <span
                    className={`rounded-full px-1.5 py-0.2 text-[9px] font-semibold ${
                      healthStatus?.is_mock
                        ? 'bg-amber-400/20 text-amber-300 border border-amber-400/30'
                        : 'bg-emerald-400/20 text-emerald-300 border border-emerald-400/30'
                    }`}
                  >
                    {healthStatus?.is_mock ? 'Mock Mode' : healthStatus?.model || 'Live LLM'}
                  </span>
                </h3>
                <p className="text-[10px] text-slate-400">Context-Aware Operational Assistant</p>
              </div>
            </div>

            <div className="flex items-center space-x-1">
              <button
                onClick={handleClear}
                disabled={messages.length === 0}
                className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-800 hover:text-slate-200 disabled:opacity-30 transition-colors"
                title="Clear conversation"
              >
                <RotateCcw className="h-4 w-4" />
              </button>
              <button
                onClick={() => setIsOpen(false)}
                className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-800 hover:text-slate-200 transition-colors"
                title="Close Copilot"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
          </div>

          {/* Message History Area */}
          <div className="flex-1 overflow-y-auto p-4 space-y-4 bg-slate-50/50">
            {messages.length === 0 ? (
              /* Welcome Greeting & Quick Prompt Chips */
              <div className="flex flex-col items-center justify-center h-full text-center px-4 py-6">
                <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-indigo-50 text-indigo-600 mb-3 border border-indigo-100 shadow-sm">
                  <Sparkles className="h-6 w-6" />
                </div>
                <h4 className="text-sm font-semibold text-slate-800">
                  How can I help you today?
                </h4>
                <p className="text-xs text-slate-500 mt-1 max-w-xs leading-relaxed">
                  I can check your leave balances, recent attendance, pending team approvals, or answer HR policy questions.
                </p>

                <div className="mt-6 w-full space-y-2">
                  <span className="text-[10px] font-bold uppercase tracking-wider text-slate-400 block mb-2">
                    Suggested Queries
                  </span>
                  {quickPrompts.map((prompt, idx) => (
                    <button
                      key={idx}
                      onClick={() => handleSend(prompt)}
                      className="w-full text-left rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs font-medium text-slate-700 hover:border-indigo-300 hover:bg-indigo-50/50 transition-colors shadow-sm flex items-center justify-between group"
                    >
                      <span className="truncate">{prompt}</span>
                      <span className="text-slate-300 group-hover:text-indigo-500 ml-1">→</span>
                    </button>
                  ))}
                </div>
              </div>
            ) : (
              messages.map((msg, idx) => {
                const isUser = msg.role === 'user';
                const tools = toolsHistory[idx];
                const citations = citationsHistory[idx];

                return (
                  <div
                    key={idx}
                    className={`flex flex-col ${isUser ? 'items-end' : 'items-start'}`}
                  >
                    <div className="flex items-end space-x-1.5 max-w-[85%]">
                      {!isUser && (
                        <div className="flex h-6 w-6 items-center justify-center rounded-full bg-indigo-600 text-white flex-shrink-0 text-[10px] font-bold">
                          AI
                        </div>
                      )}

                      <div
                        className={`rounded-2xl px-3.5 py-2.5 text-xs leading-relaxed shadow-sm ${
                          isUser
                            ? 'bg-indigo-600 text-white rounded-br-sm'
                            : 'bg-white text-slate-800 border border-slate-200/80 rounded-bl-sm'
                        }`}
                      >
                        {/* Executed Tools Indicators */}
                        {!isUser && tools && tools.length > 0 && (
                          <div className="mb-2 pb-2 border-b border-slate-100 flex flex-wrap gap-1.5">
                            {tools.map((t, tIdx) => (
                              <span
                                key={tIdx}
                                className="inline-flex items-center rounded-md bg-indigo-50 px-2 py-0.5 text-[10px] font-semibold text-indigo-700 border border-indigo-100"
                              >
                                {t.tool === 'get_my_leave_balances' && (
                                  <Calendar className="mr-1 h-3 w-3" />
                                )}
                                {t.tool === 'get_my_attendance' && (
                                  <Clock className="mr-1 h-3 w-3" />
                                )}
                                {t.tool === 'search_hr_policies' && (
                                  <FileText className="mr-1 h-3 w-3" />
                                )}
                                {t.title}
                              </span>
                            ))}
                          </div>
                        )}

                        <div className="whitespace-pre-wrap">{msg.content}</div>

                        {/* Verified Citations Drawer */}
                        {!isUser && citations && citations.length > 0 && (
                          <div className="mt-2.5 pt-2 border-t border-slate-100">
                            <button
                              onClick={() =>
                                setExpandedCitationIndex(
                                  expandedCitationIndex === idx ? null : idx
                                )
                              }
                              className="flex items-center space-x-1 text-[10px] font-bold text-indigo-600 hover:text-indigo-800"
                            >
                              <span>
                                {citations.length} Verified Policy{' '}
                                {citations.length === 1 ? 'Citation' : 'Citations'}
                              </span>
                              {expandedCitationIndex === idx ? (
                                <ChevronUp className="h-3 w-3" />
                              ) : (
                                <ChevronDown className="h-3 w-3" />
                              )}
                            </button>

                            {expandedCitationIndex === idx && (
                              <div className="mt-1.5 space-y-1.5">
                                {citations.map((c, cIdx) => (
                                  <div
                                    key={cIdx}
                                    className="rounded-lg bg-slate-50 p-2 border border-slate-200 text-[10px] text-slate-600 space-y-0.5"
                                  >
                                    <div className="font-semibold text-slate-800">
                                      {c.policy_title} ({c.section})
                                    </div>
                                    <div className="italic text-slate-500 font-mono text-[9px]">
                                      {c.excerpt}
                                    </div>
                                  </div>
                                ))}
                              </div>
                            )}
                          </div>
                        )}
                      </div>

                      {isUser && (
                        <div className="flex h-6 w-6 items-center justify-center rounded-full bg-slate-300 text-slate-700 flex-shrink-0 text-[10px]">
                          <UserIcon className="h-3 w-3" />
                        </div>
                      )}
                    </div>
                  </div>
                );
              })
            )}

            {/* Loading Indicator */}
            {isLoading && (
              <div className="flex items-center space-x-2 text-slate-400 text-xs pl-2">
                <Loader2 className="h-4 w-4 animate-spin text-indigo-600" />
                <span className="text-[11px] font-medium text-slate-500">
                  Copilot is retrieving data & thinking...
                </span>
              </div>
            )}

            {/* Error Message */}
            {errorMessage && (
              <div className="rounded-xl border border-rose-200 bg-rose-50 p-3 text-xs text-rose-700 flex items-start space-x-2">
                <AlertCircle className="h-4 w-4 text-rose-600 mt-0.5 flex-shrink-0" />
                <span className="text-[11px] leading-tight">{errorMessage}</span>
              </div>
            )}

            <div ref={messagesEndRef} />
          </div>

          {/* Input Footer */}
          <form
            onSubmit={(e) => {
              e.preventDefault();
              handleSend();
            }}
            className="border-t border-slate-200 bg-white p-3 flex items-center space-x-2"
          >
            <input
              ref={inputRef}
              type="text"
              value={inputQuery}
              onChange={(e) => setInputQuery(e.target.value)}
              placeholder="Ask Copilot about leaves, attendance, policies..."
              disabled={isLoading}
              className="flex-1 rounded-xl border border-slate-300 px-3.5 py-2 text-xs text-slate-900 focus:border-indigo-500 focus:outline-none focus:ring-1 focus:ring-indigo-500 transition-colors disabled:opacity-50"
            />
            <button
              type="submit"
              disabled={isLoading || !inputQuery.trim()}
              className="flex h-8 w-8 items-center justify-center rounded-xl bg-indigo-600 text-white shadow-sm hover:bg-indigo-700 disabled:opacity-40 transition-colors"
              title="Send message"
            >
              <Send className="h-3.5 w-3.5" />
            </button>
          </form>
        </div>
      )}
    </>
  );
};

export default CopilotDrawer;
