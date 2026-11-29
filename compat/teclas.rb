# teclas.rb — precarga del launcher: las teclas de los fangames iguales que en los emuladores (mGBA, melonDS,
# Azahar): X confirma, Z vuelve y Mayús corre. C, Intro, Espacio, Esc y el mando siguen como siempre.

# Essentials antiguos: leen el teclado con la API de Windows (GetAsyncKeyState), que contesta win32_wrap.rb.
# Se traduce la tecla que preguntan: C (confirmar) ← C o X; X (volver) ← Z; Z (correr) ← nada, queda Mayús.
if respond_to?(:common_keystate, true)
  FANGAMES_TECLAS_WIN32 = { 0x43 => [0x43, 0x58], 0x58 => [0x5A], 0x5A => [] }.freeze
  alias __fangames_keystate_original common_keystate
  def common_keystate(vkey)
    otras = FANGAMES_TECLAS_WIN32[vkey]
    return __fangames_keystate_original(vkey) unless otras
    otras.any? { |k| __fangames_keystate_original(k) == 1 } ? 1 : 0
  end
end

# Essentials modernos: usan el Input de mkxp-z, cuyas teclas por defecto son las de RPG Maker
# (C confirma, X vuelve, Z corre). Se corrige con las teclas físicas (pressex? y compañía).
# Si el juego redefine Input entero (los antiguos), esto queda pisado y manda lo de arriba.
module Input
  class << self
    { press?: :pressex?, trigger?: :triggerex?, repeat?: :repeatex? }.each do |metodo, fisica|
      next unless method_defined?(metodo) && method_defined?(fisica)
      original = instance_method(metodo)
      define_method(metodo) do |boton|
        nativo = original.bind(self).call(boton)
        if boton == Input::C then nativo || send(fisica, :X)
        elsif boton == Input::B then (nativo && !send(fisica, :X)) || send(fisica, :Z)
        elsif boton == Input::A then nativo && !send(fisica, :Z)
        else nativo
        end
      end
    end
  end
end
