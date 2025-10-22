import React from 'react';

export const MetricCard = ({ title, value, icon: Icon, color = 'text-white' }) => (
    <div className="bg-white/10 backdrop-blur-lg border border-white/20 rounded-lg p-4 flex flex-col items-center justify-center text-center h-28 w-28 hover:scale-[1.02] transition-all duration-300">
        <Icon className={`w-8 h-8 ${color} mb-2`} />
        <div>
            <p className="text-xs text-gray-300 font-semibold">{title}</p>
            <p className={`text-lg font-bold ${color}`}>{value}</p>
        </div>
    </div>
);