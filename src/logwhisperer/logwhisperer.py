#!/usr/bin/env python3
import asyncio
import json
import logging
from datetime import datetime, timedelta, timezone
from typing import Any, Optional
import boto3
from mcp.server.fastmcp import FastMCP
from mcp.server.models import InitializationOptions
from mcp.types import (
    Resource,
    Tool,
    TextContent,
    ImageContent,
    EmbeddedResource,
)

# Configurar logging con formato mejorado (Python 3.12)
logging.basicConfig(
    level=logging.INFO,
    format="{asctime} | {levelname:8} | {name} | {message}",
    style="{"
)
logger = logging.getLogger("logwhisperer")

# Crear el servidor MCP
mcp = FastMCP("LogWhisperer - Cloud Logs MCP")

# Cliente de CloudWatch
try:
    cloudwatch_client = boto3.client('logs')
    logger.info("Cliente CloudWatch inicializado exitosamente")
except Exception as e:
    logger.error(f"Error inicializando cliente CloudWatch: {e}")
    raise

@mcp.tool()
def list_log_groups(prefix: str = "", limit: int = 50) -> list[dict[str, Any]]:
    """
    Lista todos los log groups disponibles

    Args:
        prefix: Filtro de prefijo para los nombres de log groups (opcional)
        limit: Máximo número de log groups a devolver (default: 50)
    """
    try:
        params: dict[str, Any] = {'limit': limit}
        if prefix:
            params['logGroupNamePrefix'] = prefix

        response = cloudwatch_client.describe_log_groups(**params)

        log_groups = [
            {
                'name': group['logGroupName'],
                'creation_time': datetime.fromtimestamp(group['creationTime'] / 1000).isoformat(),
                'retention_days': group.get('retentionInDays', 'Never expires'),
                'stored_bytes': group.get('storedBytes', 0),
                'metric_filter_count': group.get('metricFilterCount', 0)
            }
            for group in response['logGroups']
        ]

        # Identificar tipos de servicio
        for group in log_groups:
            name = str(group['name'])
            if name.startswith('/aws/lambda/'):
                group['service'] = 'Lambda'
                group['resource_name'] = name.replace('/aws/lambda/', '')
            elif name.startswith('/aws/apigateway/'):
                group['service'] = 'API Gateway'
            elif name.startswith('/aws/ec2/'):
                group['service'] = 'EC2'
            elif name.startswith('/aws/ecs/'):
                group['service'] = 'ECS'
            elif name.startswith('/aws/rds/'):
                group['service'] = 'RDS'
            else:
                group['service'] = 'Other'
                group['resource_name'] = name

        logger.info(f"Encontrados {len(log_groups)} log groups")
        return log_groups
    except Exception as e:
        logger.error(f"Error listando log groups: {e}")
        return [{"error": str(e)}]

@mcp.tool()
def get_logs(log_group_name: str,hours: int = 1,filter_pattern: str = "",max_events: int = 100) -> dict[str, Any]:
    """
    Obtiene logs de un log group específico

    Args:
        log_group_name: Nombre del log group (ej: /aws/lambda/mi-funcion)
        hours: Número de horas hacia atrás para buscar logs (default: 1)
        filter_pattern: Patrón de filtro de CloudWatch (opcional)
        max_events: Máximo número de eventos a devolver (default: 100)
    """
    try:
        # Calcular el rango de tiempo
        end_time = datetime.now(timezone.utc)
        start_time = end_time - timedelta(hours=hours)

        start_time_ms = int(start_time.timestamp() * 1000)
        end_time_ms = int(end_time.timestamp() * 1000)

        # Obtener eventos de log
        if filter_pattern:
            response = cloudwatch_client.filter_log_events(
                logGroupName=str(log_group_name),
                startTime=int(start_time_ms),
                endTime=int(end_time_ms),
                limit=int(max_events),
                filterPattern=str(filter_pattern)
            )
        else:
            response = cloudwatch_client.filter_log_events(
                logGroupName=str(log_group_name),
                startTime=int(start_time_ms),
                endTime=int(end_time_ms),
                limit=int(max_events)
            )

        events = [
            {
                'timestamp': datetime.fromtimestamp(event['timestamp'] / 1000).isoformat(),
                'message': event['message'].strip(),
                'log_stream': event['logStreamName']
            }
            for event in response['events']
        ]

        result = {
            'log_group': log_group_name,
            'time_range': f"{start_time.isoformat()} to {end_time.isoformat()}",
            'total_events': len(events),
            'events': events,
            'service_type': _identify_service_type(log_group_name)
        }

        logger.info(f"Obtenidos {len(events)} eventos de log para {log_group_name}")
        return result

    except Exception as e:
        logger.error(f"Error obteniendo logs para {log_group_name}: {e}")
        return {'error': str(e)}

@mcp.tool()
def search_logs(search_term: str,log_groups: Optional[list[str]] = None,hours: int = 24,max_events: int = 50) -> dict[str, Any]:
    """
    Busca un término específico en uno o múltiples log groups

    Args:
        search_term: Término a buscar en los logs
        log_groups: Lista de log groups donde buscar (opcional, si no se especifica busca en Lambda)
        hours: Número de horas hacia atrás para buscar (default: 24)
        max_events: Máximo número de eventos por log group (default: 50)
    """
    try:
        if log_groups is None:
            # Buscar en todos los log groups de Lambda por defecto
            lambda_groups_response = list_log_groups(prefix="/aws/lambda/")
            if isinstance(lambda_groups_response, list) and lambda_groups_response and 'error' not in lambda_groups_response[0]:
                log_groups = [group['name'] for group in lambda_groups_response]
            else:
                return {'error': 'No se pudieron obtener log groups de Lambda'}

        end_time = datetime.now(timezone.utc)
        start_time = end_time - timedelta(hours=hours)
        start_time_ms = int(start_time.timestamp() * 1000)
        end_time_ms = int(end_time.timestamp() * 1000)

        all_results = []
        total_matches = 0

        for log_group in log_groups:
            try:
                response = cloudwatch_client.filter_log_events(
                    logGroupName=log_group,
                    startTime=start_time_ms,
                    endTime=end_time_ms,
                    filterPattern=f'"{search_term}"',
                    limit=max_events
                )

                if response['events']:
                    group_results = {
                        'log_group': log_group,
                        'service_type': _identify_service_type(log_group),
                        'matches': len(response['events']),
                        'events': [
                            {
                                'timestamp': datetime.fromtimestamp(event['timestamp'] / 1000).isoformat(),
                                'message': event['message'].strip(),
                                'log_stream': event['logStreamName']
                            }
                            for event in response['events']
                        ]
                    }
                    all_results.append(group_results)
                    total_matches += len(response['events'])

            except Exception as e:
                logger.warning(f"Error buscando en {log_group}: {e}")
                continue

        result = {
            'search_term': search_term,
            'total_log_groups_searched': len(log_groups),
            'log_groups_with_matches': len(all_results),
            'total_matches': total_matches,
            'time_range': f"Últimas {hours} horas",
            'results': all_results
        }

        logger.info(f"Búsqueda de '{search_term}': {total_matches} coincidencias en {len(all_results)} log groups")
        return result

    except Exception as e:
        logger.error(f"Error buscando '{search_term}': {e}")
        return {'error': str(e)}

@mcp.tool()
def get_error_logs(log_groups: Optional[list[str]] = None,hours: int = 24,max_events: int = 50) -> dict[str, Any]:
    """
    Obtiene logs de error de uno o múltiples log groups

    Args:
        log_groups: Lista de log groups a analizar (opcional, si no se especifica usa Lambda)
        hours: Número de horas hacia atrás para buscar errores (default: 24)
        max_events: Máximo número de eventos por log group (default: 50)
    """
    try:
        if log_groups is None:
            # Buscar en todos los log groups de Lambda por defecto
            lambda_groups_response = list_log_groups(prefix="/aws/lambda/")
            if isinstance(lambda_groups_response, list) and lambda_groups_response and 'error' not in lambda_groups_response[0]:
                log_groups = [group['name'] for group in lambda_groups_response[:10]]  # Limitar a 10
            else:
                return {'error': 'No se pudieron obtener log groups de Lambda'}

        end_time = datetime.now(timezone.utc)
        start_time = end_time - timedelta(hours=hours)
        start_time_ms = int(start_time.timestamp() * 1000)
        end_time_ms = int(end_time.timestamp() * 1000)

        # Patrón para detectar errores
        error_pattern = '?ERROR ?Exception ?Traceback ?CRITICAL ?Fatal ?failed ?timeout'

        all_results = []
        total_errors = 0

        for log_group in log_groups:
            try:
                response = cloudwatch_client.filter_log_events(
                    logGroupName=log_group,
                    startTime=start_time_ms,
                    endTime=end_time_ms,
                    filterPattern=error_pattern,
                    limit=max_events
                )

                if response['events']:
                    events = []
                    for event in response['events']:
                        message = event['message']
                        severity = 'high' if any(term in message.lower() for term in ['error', 'critical', 'fatal', 'exception']) else 'medium'

                        events.append({
                            'timestamp': datetime.fromtimestamp(event['timestamp'] / 1000).isoformat(),
                            'message': message.strip(),
                            'log_stream': event['logStreamName'],
                            'severity': severity
                        })

                    group_results = {
                        'log_group': log_group,
                        'service_type': _identify_service_type(log_group),
                        'error_count': len(events),
                        'high_severity_count': sum(1 for e in events if e['severity'] == 'high'),
                        'errors': events
                    }
                    all_results.append(group_results)
                    total_errors += len(events)

            except Exception as e:
                logger.warning(f"Error analizando errores en {log_group}: {e}")
                continue

        result = {
            'total_log_groups_analyzed': len(log_groups),
            'log_groups_with_errors': len(all_results),
            'total_errors': total_errors,
            'total_high_severity': sum(group['high_severity_count'] for group in all_results),
            'time_range': f"Últimas {hours} horas",
            'results': all_results
        }

        logger.info(f"Análisis de errores: {total_errors} errores encontrados en {len(all_results)} log groups")
        return result

    except Exception as e:
        logger.error(f"Error analizando errores: {e}")
        return {'error': str(e)}

@mcp.tool()
def get_log_streams(log_group_name: str,limit: int = 10) -> dict[str, Any]:
    """
    Lista los streams de logs más recientes de un log group

    Args:
        log_group_name: Nombre del log group
        limit: Número máximo de streams a devolver (default: 10)
    """
    try:
        response = cloudwatch_client.describe_log_streams(
            logGroupName=log_group_name,
            orderBy='LastEventTime',
            descending=True,
            limit=limit
        )

        streams = []
        for stream in response['logStreams']:
            last_event_time = stream.get('lastEventTime', 0)
            try:
                if isinstance(last_event_time, (int, float, str)) and str(last_event_time).isdigit():
                    last_event_datetime = datetime.fromtimestamp(float(last_event_time) / 1000).isoformat()
                else:
                    last_event_datetime = 'N/A'
            except (TypeError, ValueError):
                last_event_datetime = 'N/A'

            streams.append({
                'stream_name': stream['logStreamName'],
                'creation_time': datetime.fromtimestamp(stream['creationTime'] / 1000).isoformat(),
                'last_event_time': last_event_datetime,
                'stored_bytes': stream.get('storedBytes', 0),
                'upload_sequence_token': stream.get('uploadSequenceToken', 'N/A')
            })

        result = {
            'log_group': log_group_name,
            'service_type': _identify_service_type(log_group_name),
            'total_streams': len(streams),
            'streams': streams
        }

        logger.info(f"Obtenidos {len(streams)} streams para {log_group_name}")
        return result

    except Exception as e:
        logger.error(f"Error obteniendo streams para {log_group_name}: {e}")
        return {'error': str(e)}

@mcp.tool()
def whisper_insights(log_groups: list[str],query: str,hours: int = 1) -> dict[str, Any]:
    """
    Ejecuta una consulta de CloudWatch Logs Insights con el poder del LogWhisperer

    Args:
        log_groups: Lista de log groups para la consulta
        query: Consulta en lenguaje de CloudWatch Insights
        hours: Número de horas hacia atrás para la consulta (default: 1)
    """
    try:
        end_time = datetime.now(timezone.utc)
        start_time = end_time - timedelta(hours=hours)

        # Iniciar consulta
        response = cloudwatch_client.start_query(
            logGroupNames=log_groups,
            startTime=int(start_time.timestamp()),
            endTime=int(end_time.timestamp()),
            queryString=query,
            limit=100
        )

        query_id = response['queryId']

        # Esperar a que complete (timeout después de 30 segundos)
        import time
        max_wait = 30
        waited = 0

        while waited < max_wait:
            result_response = cloudwatch_client.get_query_results(queryId=query_id)
            status = result_response['status']

            if status == 'Complete':
                results = []
                for result in result_response['results']:
                    row = {}
                    for field in result:
                        row[field['field']] = field['value']
                    results.append(row)

                return {
                    'query': query,
                    'log_groups': log_groups,
                    'time_range': f"{start_time.isoformat()} to {end_time.isoformat()}",
                    'status': 'completed',
                    'result_count': len(results),
                    'results': results,
                    'whispered_by': 'LogWhisperer'
                }

            elif status == 'Failed':
                return {'error': f"Query failed: {result_response.get('status', 'Unknown error')}"}

            time.sleep(1)
            waited += 1

        return {'error': 'Query timeout after 30 seconds'}

    except Exception as e:
        logger.error(f"Error ejecutando consulta Insights: {e}")
        return {'error': str(e)}

def _identify_service_type(log_group_name: str) -> str:
    """Identifica el tipo de servicio basado en el nombre del log group"""
    if log_group_name.startswith('/aws/lambda/'):
        return 'Lambda'
    elif log_group_name.startswith('/aws/apigateway/'):
        return 'API Gateway'
    elif log_group_name.startswith('/aws/ec2/'):
        return 'EC2'
    elif log_group_name.startswith('/aws/ecs/'):
        return 'ECS'
    elif log_group_name.startswith('/aws/rds/'):
        return 'RDS'
    elif log_group_name.startswith('/aws/codebuild/'):
        return 'CodeBuild'
    elif log_group_name.startswith('/aws/codedeploy/'):
        return 'CodeDeploy'
    else:
        return 'Custom/Other'

def main():
    """Función principal para el entry point"""
    logger.info("Iniciando LogWhisperer - El susurrador de logs de AWS...")
    mcp.run()

if __name__ == "__main__":
    main()
