import { useState, useRef, useEffect, useCallback } from 'react';
import { motion, AnimatePresence } from 'motion/react';
import { Sparkles, Send, Mic, Paperclip, X, Maximize2 } from 'lucide-react';
import { Button } from '../ui/button';
import { Input } from '../ui/input';
import { Avatar, AvatarFallback } from '../ui/avatar';
import { Badge } from '../ui/badge';
import { useAuth } from '../../../contexts/AuthContext';
import { aiService } from '../../../services/ai.service';
import type { ChatMessage } from '../../../services/ai.service';

interface Message {
  role: 'user' | 'assistant';
  text: string;
  time: string;
  isStreaming?: boolean;
}

interface AIChatInterfaceProps {
  isOpen: boolean;
  onToggle: () => void;
}

const INITIAL_MESSAGE: Message = {
  role: 'assistant',
  text: "Hello! I'm AURA, your AI audit assistant. How can I help you today?",
  time: new Date().toLocaleTimeString('en-US', { hour: 'numeric', minute: '2-digit' }),
};

const SUGGESTED_PROMPTS = [
  'Summarize recent audit findings',
  'Check compliance for latest report',
  "What's my team working on?",
];

export function AIChatInterface({ isOpen, onToggle }: AIChatInterfaceProps) {
  const { user } = useAuth();
  const [messages, setMessages] = useState<Message[]>([INITIAL_MESSAGE]);
  const [input, setInput] = useState('');
  const [isStreaming, setIsStreaming] = useState(false);
  const [isExpanded, setIsExpanded] = useState(false);
  const messagesEndRef = useRef<HTMLDivElement>(null);

  const scrollToBottom = useCallback(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, []);

  useEffect(() => {
    scrollToBottom();
  }, [messages, scrollToBottom]);

  const handleSend = useCallback(() => {
    if (!input.trim() || isStreaming) return;

    const userText = input.trim();

    // Build history from current non-streaming messages (exclude initial greeting to save tokens)
    const history: ChatMessage[] = messages
      .filter(m => !m.isStreaming && m !== INITIAL_MESSAGE)
      .map(m => ({ role: m.role, content: m.text }));

    const userMessage: Message = {
      role: 'user',
      text: userText,
      time: new Date().toLocaleTimeString('en-US', { hour: 'numeric', minute: '2-digit' }),
    };

    const streamingMsg: Message = {
      role: 'assistant',
      text: '',
      time: new Date().toLocaleTimeString('en-US', { hour: 'numeric', minute: '2-digit' }),
      isStreaming: true,
    };

    setMessages(prev => [...prev, userMessage, streamingMsg]);
    setInput('');
    setIsStreaming(true);

    aiService.chatStream(
      userText,
      history,
      { userRole: user?.role },
      // onToken — append to streaming message
      (token) => {
        setMessages(prev => {
          const next = [...prev];
          const last = next[next.length - 1];
          if (last?.isStreaming) {
            next[next.length - 1] = { ...last, text: last.text + token };
          }
          return next;
        });
      },
      // onComplete
      () => {
        setMessages(prev => {
          const next = [...prev];
          const last = next[next.length - 1];
          if (last?.isStreaming) {
            next[next.length - 1] = { ...last, isStreaming: false };
          }
          return next;
        });
        setIsStreaming(false);
      },
      // onError
      (error) => {
        setMessages(prev => {
          const next = [...prev];
          const last = next[next.length - 1];
          if (last?.isStreaming) {
            next[next.length - 1] = {
              ...last,
              text: `Sorry, I encountered an error: ${error}`,
              isStreaming: false,
            };
          }
          return next;
        });
        setIsStreaming(false);
      }
    );
  }, [input, isStreaming, messages, user?.role]);

  return (
    <>
      {/* Floating Button */}
      <AnimatePresence>
        {!isOpen && (
          <motion.button
            initial={{ scale: 0, opacity: 0 }}
            animate={{ scale: 1, opacity: 1 }}
            exit={{ scale: 0, opacity: 0 }}
            onClick={onToggle}
            className="fixed bottom-8 right-8 w-16 h-16 rounded-full bg-gradient-to-br from-[#003087] to-[#0052CC] shadow-lg hover:shadow-xl transition-shadow flex items-center justify-center group z-50"
          >
            <Sparkles className="w-8 h-8 text-white group-hover:scale-110 transition-transform" />
            <motion.div
              className="absolute -top-1 -right-1 w-4 h-4 bg-[#E31E24] rounded-full"
              animate={{ scale: [1, 1.2, 1] }}
              transition={{ duration: 2, repeat: Infinity }}
            />
          </motion.button>
        )}
      </AnimatePresence>

      {/* Chat Window */}
      <AnimatePresence>
        {isOpen && (
          <motion.div
            initial={{ opacity: 0, y: 50, scale: 0.9 }}
            animate={{
              opacity: 1,
              y: 0,
              scale: 1,
              width: '400px',
              height: isExpanded ? 'calc(100vh - 88px)' : '600px',
            }}
            exit={{ opacity: 0, y: 50, scale: 0.9 }}
            transition={{ type: 'spring', damping: 20 }}
            className={`fixed ${isExpanded ? 'top-[72px] bottom-4' : 'bottom-8'} right-8 w-[400px] bg-white/70 backdrop-blur-xl border border-white/30 rounded-2xl shadow-[0_8px_32px_rgba(0,48,135,0.15)] flex flex-col overflow-hidden z-50`}
          >
            {/* Header */}
            <div className="p-4 bg-gradient-to-r from-[#003087] to-[#0052CC] text-white flex items-center justify-between">
              <div className="flex items-center gap-3">
                <div className="w-10 h-10 rounded-full bg-white/20 flex items-center justify-center">
                  <Sparkles className="w-5 h-5" />
                </div>
                <div>
                  <h3 className="font-semibold">AURA Assistant</h3>
                  <div className="flex items-center gap-1">
                    <div className={`w-2 h-2 rounded-full ${isStreaming ? 'bg-yellow-300 animate-ping' : 'bg-[#00A651] animate-pulse'}`} />
                    <p className="text-xs text-white/80">{isStreaming ? 'Thinking...' : 'Online'}</p>
                  </div>
                </div>
              </div>
              <div className="flex items-center gap-2">
                <button
                  onClick={() => setIsExpanded(!isExpanded)}
                  className="p-1.5 hover:bg-white/10 rounded-lg transition-colors"
                  title={isExpanded ? 'Contract' : 'Expand'}
                >
                  <Maximize2 className="w-4 h-4" />
                </button>
                <button onClick={onToggle} className="p-1.5 hover:bg-white/10 rounded-lg transition-colors">
                  <X className="w-4 h-4" />
                </button>
              </div>
            </div>

            {/* Context Indicator */}
            <div className="px-4 py-2 bg-blue-50 border-b border-blue-100">
              <p className="text-xs text-[#003087] flex items-center gap-2">
                <Badge variant="outline" className="text-xs border-[#003087] text-[#003087]">
                  Context Aware
                </Badge>
                I can see your current audit workspace
              </p>
            </div>

            {/* Messages */}
            <div className="flex-1 overflow-y-auto p-4 space-y-4">
              {messages.map((message, idx) => (
                <div
                  key={idx}
                  className={`flex ${message.role === 'user' ? 'justify-end' : 'justify-start'}`}
                >
                  {message.role === 'assistant' && (
                    <Avatar className="w-8 h-8 mr-2 flex-shrink-0">
                      <AvatarFallback className="bg-[#003087]/10 text-[#003087]">
                        <Sparkles className="w-4 h-4" />
                      </AvatarFallback>
                    </Avatar>
                  )}
                  <div
                    className={`max-w-[75%] rounded-2xl px-4 py-2 ${
                      message.role === 'user'
                        ? 'bg-[#003087] text-white rounded-br-sm'
                        : 'bg-white border border-gray-200 rounded-bl-sm'
                    }`}
                  >
                    <p className="text-sm whitespace-pre-line">
                      {message.text || (message.isStreaming ? '' : '...')}
                      {message.isStreaming && (
                        <span className="inline-block w-0.5 h-3.5 ml-0.5 bg-current align-middle animate-pulse" />
                      )}
                    </p>
                    {!message.isStreaming && (
                      <p className={`text-xs mt-1 ${message.role === 'user' ? 'text-white/60' : 'text-muted-foreground'}`}>
                        {message.time}
                      </p>
                    )}
                  </div>
                </div>
              ))}
              <div ref={messagesEndRef} />
            </div>

            {/* Suggested Prompts */}
            {messages.length <= 1 && (
              <div className="px-4 py-2 flex gap-2 overflow-x-auto">
                {SUGGESTED_PROMPTS.map((prompt, idx) => (
                  <button
                    key={idx}
                    onClick={() => setInput(prompt)}
                    className="px-3 py-1.5 bg-gray-100 hover:bg-gray-200 text-xs rounded-full whitespace-nowrap transition-colors"
                  >
                    {prompt}
                  </button>
                ))}
              </div>
            )}

            {/* Input Area */}
            <div className="p-4 border-t border-gray-200 bg-white/50">
              <div className="flex items-end gap-2">
                <div className="flex-1 relative">
                  <Input
                    value={input}
                    onChange={(e) => setInput(e.target.value)}
                    onKeyDown={(e) => e.key === 'Enter' && !e.shiftKey && handleSend()}
                    placeholder="Type your audit query..."
                    className="pr-20 bg-white"
                    disabled={isStreaming}
                  />
                  <div className="absolute right-2 bottom-2 flex items-center gap-1">
                    <button className="p-1.5 hover:bg-gray-100 rounded-lg transition-colors">
                      <Mic className="w-4 h-4 text-muted-foreground" />
                    </button>
                    <button className="p-1.5 hover:bg-gray-100 rounded-lg transition-colors">
                      <Paperclip className="w-4 h-4 text-muted-foreground" />
                    </button>
                  </div>
                </div>
                <Button
                  onClick={handleSend}
                  size="icon"
                  className="bg-[#003087] hover:bg-[#003087]/90 h-10 w-10"
                  disabled={isStreaming || !input.trim()}
                >
                  <Send className="w-4 h-4" />
                </Button>
              </div>
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </>
  );
}
