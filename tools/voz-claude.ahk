; Voz -> Claude con un solo atajo (Windows 10/11, AutoHotkey v2)
; Ctrl + Win + X: 1a pulsacion = empieza a dictar, 2a pulsacion = para y envia con Enter.
; Antes de usarlo: pon el cursor en la caja de mensaje de Claude y silencia el micro en Teams.
#Requires AutoHotkey v2.0

recording := false

^#x:: {
    global recording
    if !recording {
        recording := true
        Send "#h"                 ; abre el dictado de Windows (Win+H)
        ToolTip "Grabando... (Ctrl+Win+X para enviar)"
    } else {
        recording := false
        Send "#h"                 ; cierra el dictado
        Sleep 700                 ; deja que Windows termine de escribir el texto
        Send "{Enter}"            ; envia el prompt
        ToolTip "Enviado"
        SetTimer () => ToolTip(), -1500
    }
}
