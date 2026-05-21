import { toast as sonnerToast } from 'sonner';

export interface ToastOptions {
  title?: string;
  description?: string;
  variant?: 'default' | 'destructive';
}

export const toast = sonnerToast;

export function useToast() {
  return {
    toast: (options: ToastOptions) => sonnerToast(options.title || '', options),
    success: (title: string, description?: string) => sonnerToast.success(title, { description }),
    error: (title: string, description?: string) => sonnerToast.error(title, { description }),
    warning: (title: string, description?: string) => sonnerToast.warning(title, { description }),
    info: (title: string, description?: string) => sonnerToast.info(title, { description }),
  };
}