"""
Exceções customizadas para validações de regras de negócio do refeitório.
Atende ao requisito POO // 07 (Herança de Exception).
"""


class ErroRefeitorio(Exception):
    """Exceção base para erros de negócio do sistema do refeitório."""
    pass


class AutenticacaoError(ErroRefeitorio):
    """Lançada quando matrícula ou senha são inválidas."""
    pass


class HorarioInvalidoError(ErroRefeitorio):
    """Lançada quando uma ação é tentada fora da janela de horário permitida."""
    pass


class AlunoBloqueadoError(ErroRefeitorio):
    """Lançada quando um aluno bloqueado tenta solicitar almoço."""
    pass


class SolicitacaoDuplicadaError(ErroRefeitorio):
    """Lançada quando o estudante já realizou a ação prevista para o dia."""
    pass


class ValidacaoDadosError(ErroRefeitorio):
    """Lançada quando dados inválidos são atribuídos via setters."""
    pass
