"""
Example usage:

OPERATORS = {
    "MINUS": "minus",
    "EQ": "eq",
    "OR": "or",
    "AND": "and",
}

example = {
    "conditions": {
        "and": {
            "eval": [
                {
                    "eq": {
                        "eval": "Payments.invoice.is_active",
                        "value": "Approved",
                    }
                },
                {
                    "eq": {
                        "eval": "Payments.invoice.status",
                        "value": "Approved",
                    }
                },
            ],
            "then": [] # Executions here
        }
    }
}

"""

import operator


class AST:
    """
    A class for matching conditions in a dynamic field configuration.
    This class uses the Abstract Syntax Tree (AST) concept to evaluate
    complex logical and arithmetic expressions.
    """

    def __init__(self, operator, eval_expr, instance=None):
        """
        Initialize the AST with an operator and evaluation expression.

        :param operator: The operation to be performed (e.g., 'eq', 'and', 'or')
        :param eval_expr: The expression to be evaluated
        :param instance: Optional instance for ORM queries
        """
        # self.orm_query_handler = # add your db or any handler to get exp value
        # self.instance = # DB class instance or any Data class
        self.operator = operator
        self.eval_expr = eval_expr

        if isinstance(self.eval_expr.get("value", None), dict):
            _value = self._get_value(self.eval_expr["value"]["eval"])
            self.eval_expr["value"] = _value

    def evaluate(self):
        """
        Evaluates the condition based on the operator and expression.
        This method dynamically calls the appropriate evaluation method
        based on the operator.

        :return: The result of the evaluation
        """

        method_name = f"_{self.operator.lower()}"
        method = getattr(self, method_name, self._unknown)
        return method()

    def _eq(self):
        """
        Evaluates equality condition.

        :return: Tuple (bool, value) where bool indicates if condition is met
        """
        eval = self.eval_expr["eval"]
        value = self._get_value(eval)
        return value == self.eval_expr["value"], value

    def _in(self):
        """
        Evaluates in array condition.
        :return: Tuple (bool, value) where bool indicates if condition is met
        """
        eval = self.eval_expr["eval"]
        value = self._get_value(eval)
        return value in self.eval_expr["value"], value

    def _not(self):
        """
        Evaluates negation condition.

        :return: Tuple (bool, value) where bool indicates if condition is met
        """
        eval = self.eval_expr["eval"]
        value = self._get_value(eval)
        return value != self.eval_expr["value"], value

    def _and(self):
        """
        Evaluates logical AND condition.

        :return: Tuple (bool, 0) where bool indicates if both conditions are met
        """
        eval = self.eval_expr["eval"]
        left_result = self._subexpression(eval[0])
        right_result = self._subexpression(eval[1])
        return left_result and right_result, 0

    def _or(self):
        """
        Evaluates logical OR condition.

        :return: Tuple (bool, 0) where bool indicates if either condition is met
        """
        eval = self.eval_expr["eval"]
        left_result = self._subexpression(eval[0])
        if left_result:
            return True, 0
        right_result = self._subexpression(eval[1])
        return right_result, 0

    def _minus(self):
        """
        Evaluates subtraction operation.

        :return: Tuple (True, result) where result is the difference
        """
        return self._arithmetic(operator.sub)

    def _add(self):
        """
        Evaluates addition operation.

        :return: Tuple (True, result) where result is the sum
        """
        return self._arithmetic(operator.add)

    def _gte(self):
        """
        Evaluates greater than or equal to condition.

        :return: Tuple (bool, value) where bool indicates if condition is met
        """
        eval = self.eval_expr["eval"]
        value = self._get_value(eval) or 0

        return value >= self.eval_expr["value"], value

    def _gt(self):
        """
        Evaluates greater than condition.

        :return: Tuple (bool, value) where bool indicates if condition is met
        """
        eval = self.eval_expr["eval"]
        value = self._get_value(eval) or 0
        return value > self.eval_expr["value"], value

    def _lte(self):
        """
        Evaluates less than or equal to condition.

        :return: Tuple (bool, value) where bool indicates if condition is met
        """
        eval = self.eval_expr["eval"]
        value = self._get_value(eval) or 0
        return value <= self.eval_expr["value"], value

    def _lt(self):
        """
        Evaluates less than condition.

        :return: Tuple (bool, value) where bool indicates if condition is met
        """
        eval = self.eval_expr["eval"]
        value = self._get_value(eval) or 0
        return value < self.eval_expr["value"], value

    def _unknown(self):
        """
        Handles unknown operators by raising an exception.

        :raises ValueError: If the operator is not recognized
        """
        raise ValueError(f"Unknown operator: {self.operator}")

    def _get_value(self, eval):
        """
        Retrieves the value from an evaluation expression.
        If the expression contains another operator, it recursively evaluates it.

        :param eval: The evaluation expression
        :return: The resulting value
        """
        pass

    def _subexpression(self, expr):
        """
        Evaluates a subexpression by creating a new AST instance.

        :param expr: The subexpression to evaluate
        :return: The result of the subexpression evaluation
        """
        # Get operator
        key = expr.get("operator", None)

        # Get value
        sub_ast = AST(self.session, key, expr, self.instance)
        sub_ast.orm_query_handler = self.orm_query_handler
        return sub_ast.evaluate()[0]

    def _arithmetic(self, op):
        """
        Performs arithmetic operations (addition or subtraction).

        :param op: The arithmetic operation function (e.g., operator.add, operator.sub)
        :return: Tuple (True, result) where result is the outcome of the arithmetic operation
        """
        eval = self.eval_expr["eval"]
        left = self.orm_query_handler.execute(eval[0]) or 0
        right = self.orm_query_handler.execute(eval[1]) or 0
        return True, op(left, right)


class DAG:
    """
    A separate class that orchestrates the AST execution in a
    Directed Acyclic Graph manner without modifying the AST class.
    """

    def __init__(self, config, orm_handler=None, instance=None):
        self.config = config
        self.orm_handler = orm_handler
        self.instance = instance
        self.results_cache = {}  # Map of node_id to its evaluated result

    def _get_node_id(self, expr):
        # Using id() as a unique identifier for dictionary objects in the tree
        return id(expr)

    def flatten_dependencies(self, expr):
        """
        Post-order traversal to ensure children (dependencies)
        are added to the list before the parent.
        """
        nodes = []

        # Get the operator and data
        op = next(iter(expr))
        data = expr[op]

        # Look for nested expressions in 'eval'
        eval_part = data.get("eval")
        if isinstance(eval_part, list):
            for item in eval_part:
                if isinstance(item, dict):
                    nodes.extend(self.flatten_dependencies(item))
        elif isinstance(eval_part, dict):
            nodes.extend(self.flatten_dependencies(eval_part))

        # Add current node after children (Bottom-Up)
        nodes.append(expr)
        return nodes

    def execute(self):
        """
        Executes the flattened nodes.
        Replaces nested dicts with pre-computed values before calling AST.
        """
        # 1. Convert Tree to a flat list of dependencies
        # This naturally creates our "Graph" execution order
        execution_queue = self.flatten_dependencies(self.config)

        last_result = None

        for node in execution_queue:
            node_id = self._get_node_id(node)
            operator = next(iter(node))
            original_data = node[operator]

            # 2. Preparation: Replace nested dicts with actual values
            # from our results_cache so the AST class doesn't have to recurse.
            prepared_data = original_data.copy()
            eval_val = prepared_data.get("eval")

            if isinstance(eval_val, list):
                prepared_data["eval"] = [
                    self.results_cache[id(i)] if isinstance(i, dict) else i
                    for i in eval_val
                ]
            elif isinstance(eval_val, dict):
                prepared_data["eval"] = self.results_cache[id(eval_val)]

            # 3. Execution: Hand off the "flat" node to your existing AST class
            # Since we replaced dicts with values, AST._subexpression won't be triggered.
            executor = AST(operator, prepared_data, self.instance)
            executor.orm_query_handler = self.orm_handler

            # evaluate() returns (bool/value, raw_value)
            res, _ = executor.evaluate()

            # Store result for parent nodes to use
            self.results_cache[node_id] = res
            last_result = res

        return last_result


class MockHandler:
    def execute(self, val):
        data = {"Invoice.total": 1500, "Invoice.tax": 300, "Invoice.status": "Active"}
        return data.get(val, 0)


config = {
    "and": {
        "eval": [
            {"eq": {"eval": "Invoice.status", "value": "Active"}},
            {
                "gt": {
                    "eval": {"minus": {"eval": ["Invoice.total", "Invoice.tax"]}},
                    "value": 1000,
                }
            },
        ]
    }
}

# Run it
dag = DAG(config, orm_handler=MockHandler())
result = dag.execute()
print(f"Final Result: {result}")  # Output: True
