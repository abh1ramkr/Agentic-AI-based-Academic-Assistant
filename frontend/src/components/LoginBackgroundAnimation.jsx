import React, { useEffect, useState, useMemo } from 'react';
import Particles, { initParticlesEngine } from '@tsparticles/react';
import { loadSlim } from '@tsparticles/slim';
import { useTheme } from '../context/ThemeContext';

const LoginBackgroundAnimation = () => {
    const [init, setInit] = useState(false);
    const { theme } = useTheme();
    const [mousePos, setMousePos] = useState({ x: 0, y: 0 });

    useEffect(() => {
        initParticlesEngine(async (engine) => {
            await loadSlim(engine);
        }).then(() => {
            setInit(true);
        });

        const handleMouseMove = (e) => {
            setMousePos({
                x: (e.clientX / window.innerWidth - 0.5) * 40,
                y: (e.clientY / window.innerHeight - 0.5) * 40
            });
        };

        window.addEventListener('mousemove', handleMouseMove);
        return () => window.removeEventListener('mousemove', handleMouseMove);
    }, []);

    const particlesOptions = useMemo(() => {
        const isDark = theme === 'dark';
        const pColor1 = isDark ? '#91A56E' : '#606E52';
        const pColor2 = isDark ? '#7E9260' : '#91A56E';

        return {
            background: { color: { value: 'transparent' } },
            fpsLimit: 120,
            interactivity: {
                events: {
                    onHover: {
                        enable: true,
                        mode: 'repulse',
                    },
                },
                modes: {
                    repulse: {
                        distance: 120,
                        duration: 0.4,
                    },
                },
            },
            particles: {
                color: { value: [pColor1, pColor2] },
                links: { enable: false },
                move: {
                    direction: 'none',
                    enable: true,
                    outModes: { default: 'bounce' },
                    random: true,
                    speed: 0.4,
                    straight: false,
                },
                number: {
                    density: { enable: true, area: 800 },
                    value: 85,
                },
                opacity: {
                    value: isDark ? 0.35 : 0.25,
                },
                shape: { type: 'circle' },
                size: { value: { min: 2, max: 4 } },
            },
            detectRetina: true,
        };
    }, [theme]);

    return (
        <div style={{
            position: 'fixed',
            top: 0,
            left: 0,
            width: '100%',
            height: '100%',
            zIndex: 0,
            pointerEvents: 'none',
            overflow: 'hidden',
            background: 'var(--login-grad-bg)',
            transition: 'background 0.5s ease'
        }}>
            {/* Parallax Blobs */}
            <div style={{
                position: 'absolute',
                top: '20%',
                left: '20%',
                width: '600px',
                height: '600px',
                background: 'radial-gradient(circle, var(--blob-color-1), transparent 70%)',
                filter: 'blur(100px)',
                borderRadius: '50%',
                animation: 'float-blob-1 30s infinite ease-in-out',
                transform: `translate(${mousePos.x}px, ${mousePos.y}px)`
            }} />
            <div style={{
                position: 'absolute',
                bottom: '10%',
                right: '15%',
                width: '700px',
                height: '700px',
                background: 'radial-gradient(circle, var(--blob-color-2), transparent 70%)',
                filter: 'blur(120px)',
                borderRadius: '50%',
                animation: 'float-blob-2 35s infinite ease-in-out',
                transform: `translate(${mousePos.x * -0.8}px, ${mousePos.y * -0.8}px)`
            }} />
            <div style={{
                position: 'absolute',
                top: '50%',
                left: '60%',
                width: '500px',
                height: '500px',
                background: 'radial-gradient(circle, var(--blob-color-1), transparent 70%)',
                filter: 'blur(90px)',
                borderRadius: '50%',
                animation: 'float-blob-3 28s infinite ease-in-out',
                transform: `translate(${mousePos.x * 0.5}px, ${mousePos.y * 0.5}px)`
            }} />

            {init && (
                <Particles
                    id="tsparticles"
                    options={particlesOptions}
                    style={{ position: 'absolute', top: 0, left: 0, width: '100%', height: '100%' }}
                />
            )}
        </div>
    );
};

export default LoginBackgroundAnimation;
