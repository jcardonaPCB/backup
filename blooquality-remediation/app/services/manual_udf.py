import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app.services.udf_functions import UdfValidator

casos = [
    "CL 22N 6AN 33",

    "CL 10 SUR 50FF 28 PRIMER PLA OF ICINA 402",

]

for direccion in casos:
    remediada = UdfValidator.remediar_direccion(direccion)
    valida = UdfValidator.es_direccion_valida(remediada, "CO")
    print({
        "original": direccion,
        "remediada": remediada,
        "valida": valida,
    })




casos_c = [
        "ServicioalCliente.Co@Chubb.com,saira.garzon.quintero@aon.com,carmen.pinzon.ustate@aon.com",
        "ServicioalCliente.Co@Chubb.com,saira.garzon.quintero@aon.com,carmen.pinzon.ustate@aon.com",
        "david.rada@zurich.com,saira.garzon.quintero@aon.com,carmen.pinzon.ustate@aon.com",
        "SEGUREXPO@SEGUREXPO.COM,saira.garzon.quintero@aon.com,carmen.pinzon.ustate@aon.com",
        "SEGUREXPO@SEGUREXPO.COM,saira.garzon.quintero@aon.com,carmen.pinzon.ustate@aon.com",
        "SEGUREXPO@SEGUREXPO.COM,saira.garzon.quintero@aon.com,carmen.pinzon.ustate@aon.com",
        "ventasb2b@districandelariacom",
        "k.pico@prosoindsas.com,regionalnorte@prosoindsas.com",
        "k.pico@prosoindsas.com,regionalnorte@prosoindsas.com",
        "acingeventas@gmailcom",
        "90920236",
        "administracion@vl-ingenieria.com,COORDINADOR2@VL-INGENIERIA.COM",
        "roger-delcastillo@hotmail.com,asistente@dimared.net",
        "roger-delcastillo@hotmail.com,asistente@dimared.net",
        "servicioalcliente@seirisas.com,carlosarciniegas@seirisas.com",
        "CARTERA@SOLUNION.CO,saira.garzon.quintero@aon.com,carmen.pinzon.ustate@aon.com" ,
]

for correo in casos_c:
    remediado = UdfValidator.remediar_correo(correo)
    print(
         remediado
    )
