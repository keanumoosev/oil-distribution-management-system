type Tone = 'gray' | 'amber' | 'blue' | 'green' | 'red' | 'purple';

const TONES: Record<Tone, string> = {
  gray: 'bg-gray-100 text-gray-800 ring-gray-300',
  amber: 'bg-amber-100 text-amber-900 ring-amber-300',
  blue: 'bg-blue-100 text-blue-900 ring-blue-300',
  green: 'bg-green-100 text-green-900 ring-green-300',
  red: 'bg-red-100 text-red-900 ring-red-300',
  purple: 'bg-purple-100 text-purple-900 ring-purple-300',
};

const Badge = ({ tone = 'gray', icon, children }: { tone?: Tone; icon?: React.ReactNode; children: React.ReactNode }) => (
  <span className={`inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-xs font-semibold ring-1 ring-inset ${TONES[tone]}`}>
    {icon}
    {children}
  </span>
);

export default Badge;
