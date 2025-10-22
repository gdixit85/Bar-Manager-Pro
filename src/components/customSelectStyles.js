export const customSelectStyles = {
    control: (provided) => ({
        ...provided,
        backgroundColor: 'rgba(255, 255, 255, 0.05)',
        border: '1px solid rgba(255, 255, 255, 0.2)',
        borderRadius: '0.5rem',
        padding: '0.1rem',
        color: 'white',
        '&:hover': { borderColor: 'rgba(255, 255, 255, 0.4)' },
    }),
    singleValue: (provided) => ({ ...provided, color: 'white' }),
    menu: (provided) => ({
        ...provided,
        backgroundColor: '#1A1F26',
        border: '1px solid rgba(255, 255, 255, 0.2)',
    }),
    option: (provided, state) => ({
        ...provided,
        backgroundColor: state.isSelected ? '#D4AF37' : state.isFocused ? 'rgba(255, 255, 255, 0.1)' : '#1A1F26',
        color: state.isSelected ? 'black' : 'white',
        '&:active': { backgroundColor: '#D4AF37' },
    }),
    input: (provided) => ({ ...provided, color: 'white' }),
};